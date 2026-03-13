"""
AXIOM LangGraph Agent Graph
7-node StateGraph for industrial fault diagnosis orchestration.
All nodes append their name to agent_path before doing any work.
"""

import asyncio
import json
import logging
import re
import time
from typing import Optional, Any, List

from langgraph.graph import StateGraph, END
from typing_extensions import TypedDict

logger = logging.getLogger(__name__)


# ─── AGENT STATE ─────────────────────────────────────────────────────────────

class AXIOMState(TypedDict):
    session_id: str
    query: str
    asset_tag: Optional[str]
    alarm_codes: List[str]
    intent: str
    retrieved_chunks: List[dict]
    alarm_data: List[dict]
    equipment_context: dict
    diagnosis: str
    agent_path: List[str]
    citations: List[dict]
    prompt_version_used: str
    safety_cleared: bool
    safety_prefix: str
    safety_score: float
    final_response: str
    streaming_queue: Any
    error: Optional[str]
    # Timing
    start_time: float
    retrieval_latency_ms: int
    groq_latency_ms: int
    tokens_in: int
    tokens_out: int


# ─── HELPER: send SSE update ──────────────────────────────────────────────────

async def _send_sse(queue: Any, event_type: str, data: dict):
    """Put an SSE event into the streaming queue."""
    if queue is None:
        return
    try:
        await queue.put({"event": event_type, "data": data})
    except Exception as e:
        logger.warning(f"Failed to send SSE event {event_type}: {e}")


# ─── NODE 1: INTENT CLASSIFIER ────────────────────────────────────────────────

async def intent_classifier_node(state: AXIOMState) -> dict:
    """Classify query intent and extract asset tags and alarm codes."""
    state["agent_path"] = state.get("agent_path", []) + ["intent_classifier"]

    await _send_sse(state.get("streaming_queue"), "agent_update", {
        "node": "intent_classifier",
        "status": "running",
        "message": "Analyzing query intent and extracting context...",
    })

    from utils.groq_client import groq_call
    from prompts.registry import fill_prompt
    from guardrails.output_validator import validate_and_parse, IntentClassifierOutput
    from models.database import SessionLocal
    from models.orm_models import Equipment

    # Get all asset tags for context
    db = SessionLocal()
    try:
        asset_tags = [e.asset_tag for e in db.query(Equipment).all()]
    finally:
        db.close()

    messages = [{
        "role": "user",
        "content": fill_prompt(
            "intent_classifier",
            query=state["query"],
            asset_tags=", ".join(asset_tags),
        )
    }]

    try:
        response = await groq_call(
            task_type="classify",
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=500,
        )
        raw = response.choices[0].message.content
        parsed, success = validate_and_parse(raw, IntentClassifierOutput)

        if success and parsed:
            # Also run regex on query for alarm codes
            alarm_regex = re.findall(
                r'\b(?:E-\d{3,4}|FAULT-\w+|ALM-\d{3}|ERR-\w+|F-\d{3}|[A-Z]{2,5}-\d{3,4})\b',
                state["query"],
                re.IGNORECASE,
            )
            combined_alarms = list(set(parsed.alarm_codes + alarm_regex))

            # If no asset_tag from LLM, check if query contains any asset tag directly
            asset_tag = parsed.asset_tag
            if not asset_tag:
                for tag in asset_tags:
                    if tag.lower() in state["query"].lower():
                        asset_tag = tag
                        break

            await _send_sse(state.get("streaming_queue"), "start", {
                "session_id": state["session_id"],
                "intent": parsed.intent,
                "asset_tag_resolved": asset_tag,
                "urgency": parsed.urgency,
            })

            return {
                "intent": parsed.intent,
                "asset_tag": asset_tag or state.get("asset_tag"),
                "alarm_codes": combined_alarms,
                "agent_path": state["agent_path"],
            }
    except Exception as e:
        logger.error(f"Intent classifier error: {e}")

    # Fallback
    return {
        "intent": "fault_diagnosis",
        "asset_tag": state.get("asset_tag"),
        "alarm_codes": [],
        "agent_path": state["agent_path"],
    }


# ─── NODE 2: EQUIPMENT RESOLVER ───────────────────────────────────────────────

async def equipment_resolver_node(state: AXIOMState) -> dict:
    """Resolve equipment context from asset_tag. Pure Python, no LLM."""
    state["agent_path"] = state.get("agent_path", []) + ["equipment_resolver"]

    from tools.equipment_tools import get_equipment_by_tag, fuzzy_match_equipment
    from models.database import SessionLocal

    db = SessionLocal()
    try:
        equipment = None
        asset_tag = state.get("asset_tag")

        if asset_tag:
            equipment = get_equipment_by_tag(db, asset_tag)

        if not equipment:
            equipment = fuzzy_match_equipment(db, state["query"])
            if equipment:
                asset_tag = equipment["asset_tag"]

        if not equipment:
            equipment = {}
    finally:
        db.close()

    return {
        "equipment_context": equipment,
        "asset_tag": asset_tag if equipment else state.get("asset_tag"),
        "agent_path": state["agent_path"],
    }


# ─── NODE 3: ALARM ENRICHER ───────────────────────────────────────────────────

async def alarm_enricher_node(state: AXIOMState) -> dict:
    """Look up alarm codes in SQLite. Pure Python, no LLM."""
    state["agent_path"] = state.get("agent_path", []) + ["alarm_enricher"]

    alarm_codes = state.get("alarm_codes", [])
    if not alarm_codes:
        return {"alarm_data": [], "agent_path": state["agent_path"]}

    from tools.equipment_tools import enrich_alarm_codes
    from models.database import SessionLocal

    db = SessionLocal()
    try:
        alarm_data = enrich_alarm_codes(db, alarm_codes)
    finally:
        db.close()

    return {
        "alarm_data": alarm_data,
        "agent_path": state["agent_path"],
    }


# ─── NODE 4: MULTI-SOURCE RETRIEVER ──────────────────────────────────────────

async def multi_source_retriever_node(state: AXIOMState) -> dict:
    """Retrieve relevant chunks from all 3 ChromaDB collections."""
    state["agent_path"] = state.get("agent_path", []) + ["multi_source_retriever"]

    await _send_sse(state.get("streaming_queue"), "agent_update", {
        "node": "multi_source_retriever",
        "status": "running",
        "message": "Searching 3 knowledge sources: manuals, maintenance history, SOPs...",
    })

    from rag.retriever import retrieve_multi_source

    # Determine equipment type from context
    equipment_context = state.get("equipment_context", {})
    asset_tag = state.get("asset_tag")
    equipment_type = ""
    if asset_tag:
        for eq_type in ["CNC", "CONV", "PRESS", "PUMP", "PLC"]:
            if asset_tag.startswith(eq_type[:3]):
                equipment_type = eq_type
                break

    start = time.time()
    result = await retrieve_multi_source(
        query=state["query"],
        asset_tag=asset_tag,
        top_k_per_source=4,
        rerank=True,
        equipment_type=equipment_type,
    )
    retrieval_latency = int((time.time() - start) * 1000)

    # Convert RetrievedChunk objects to dicts for state
    chunks_as_dicts = [
        {
            "source_type": c.source_type,
            "doc_id": c.doc_id,
            "chunk_id": c.chunk_id,
            "content": c.content,
            "relevance_score": c.relevance_score,
            "final_score": c.final_score,
            "metadata": c.metadata,
            "title": c.title,
            "verified": c.verified,
        }
        for c in result.chunks
    ]

    citations = [
        {
            "source_type": c.source_type,
            "doc_id": c.doc_id,
            "chunk_id": c.chunk_id,
            "title": c.title,
            "relevance_score": c.relevance_score,
            "verified": c.verified,
            "metadata": c.metadata,
        }
        for c in result.chunks
    ]

    await _send_sse(state.get("streaming_queue"), "retrieval_complete", {
        "chunks_found": result.source_counts,
        "top_sources": [
            {"title": c.title, "type": c.source_type, "score": round(c.relevance_score, 3)}
            for c in result.chunks[:3]
        ],
        "expanded_queries": result.expanded_queries,
    })

    return {
        "retrieved_chunks": chunks_as_dicts,
        "citations": citations,
        "retrieval_latency_ms": retrieval_latency,
        "agent_path": state["agent_path"],
    }


# ─── NODE 5: SAFETY GUARDRAIL ─────────────────────────────────────────────────

async def safety_guardrail_node(state: AXIOMState) -> dict:
    """Check for safety-critical procedures and add warnings."""
    state["agent_path"] = state.get("agent_path", []) + ["safety_guardrail"]

    from guardrails.safety_guard import check_safety

    # Use an empty response draft for pre-generation check
    safety_result = await check_safety(
        query=state["query"],
        response_draft="",  # Pre-check before generation
        equipment_context=state.get("equipment_context", {}),
        session_id=state["session_id"],
    )

    return {
        "safety_cleared": True,  # Always clear — we just add warnings
        "safety_prefix": safety_result.get("safety_prefix", ""),
        "safety_score": safety_result.get("safety_score", 1.0),
        "agent_path": state["agent_path"],
    }


# ─── NODE 6: FAULT DIAGNOSER ─────────────────────────────────────────────────

async def fault_diagnoser_node(state: AXIOMState) -> dict:
    """Main diagnosis node. Uses 70B model with streaming."""
    state["agent_path"] = state.get("agent_path", []) + ["fault_diagnoser"]

    await _send_sse(state.get("streaming_queue"), "agent_update", {
        "node": "fault_diagnoser",
        "status": "running",
        "message": "AXIOM reasoning across retrieved knowledge...",
    })

    from utils.groq_client import groq_call_stream
    from prompts.registry import fill_prompt, get_active_version
    from tools.equipment_tools import (
        format_equipment_context, format_alarm_data, format_retrieved_chunks
    )

    # Format context for prompt
    retrieved_chunks_raw = state.get("retrieved_chunks", [])

    # Convert dicts back to objects for formatting
    class ChunkProxy:
        def __init__(self, d):
            self.source_type = d.get("source_type", "")
            self.title = d.get("title", "")
            self.content = d.get("content", "")
            self.relevance_score = d.get("relevance_score", 0)
            self.metadata = d.get("metadata", {})

    chunks = [ChunkProxy(c) for c in retrieved_chunks_raw]

    manual_chunks = format_retrieved_chunks(chunks, "manual")
    resolution_chunks = format_retrieved_chunks(chunks, "resolution")
    sop_chunks = format_retrieved_chunks(chunks, "sop")
    alarm_data_str = format_alarm_data(state.get("alarm_data", []))
    equipment_str = format_equipment_context(state.get("equipment_context") or None)

    prompt_version = get_active_version("fault_diagnosis")

    try:
        prompt_text = fill_prompt(
            "fault_diagnosis",
            equipment_context=equipment_str,
            manual_chunks=manual_chunks,
            resolution_chunks=resolution_chunks,
            sop_chunks=sop_chunks,
            alarm_data=alarm_data_str,
            query=state["query"],
        )
    except Exception as e:
        logger.error(f"Prompt fill error: {e}")
        prompt_text = f"Diagnose this industrial fault: {state['query']}"

    messages = [{"role": "user", "content": prompt_text}]

    # Stream tokens
    full_response = []
    groq_start = time.time()
    tokens_in = len(prompt_text.split())
    tokens_out = 0

    try:
        async for chunk_text in groq_call_stream(
            task_type="diagnose",
            messages=messages,
            temperature=0.2,
            max_tokens=3000,
        ):
            full_response.append(chunk_text)
            tokens_out += 1
            await _send_sse(state.get("streaming_queue"), "token", {"text": chunk_text})
    except Exception as e:
        logger.error(f"Streaming error in fault_diagnoser: {e}")
        # Fallback to non-streaming
        try:
            from utils.groq_client import groq_call
            response = await groq_call("diagnose", messages, temperature=0.2, max_tokens=3000)
            text = response.choices[0].message.content
            full_response = [text]
            tokens_out = response.usage.completion_tokens if hasattr(response, 'usage') else len(text.split())
            tokens_in = response.usage.prompt_tokens if hasattr(response, 'usage') else tokens_in
            # Send as single token update
            for word in text.split(' '):
                await _send_sse(state.get("streaming_queue"), "token", {"text": word + " "})
        except Exception as e2:
            logger.error(f"Fallback LLM call failed: {e2}")
            full_response = ["Unable to generate diagnosis. Please check your Groq API key and try again."]

    groq_latency = int((time.time() - groq_start) * 1000)
    diagnosis = "".join(full_response)

    return {
        "diagnosis": diagnosis,
        "prompt_version_used": f"fault_diagnosis v{prompt_version}",
        "groq_latency_ms": groq_latency,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "agent_path": state["agent_path"],
    }


# ─── NODE 7: RESPONSE ASSEMBLER ──────────────────────────────────────────────

async def response_assembler_node(state: AXIOMState) -> dict:
    """Combine all outputs into final response. Trigger async eval."""
    state["agent_path"] = state.get("agent_path", []) + ["response_assembler"]

    from guardrails.hallucination_guard import check_hallucination

    diagnosis = state.get("diagnosis", "")
    safety_prefix = state.get("safety_prefix", "")

    # Combine safety prefix + diagnosis
    final_response = safety_prefix + diagnosis if safety_prefix else diagnosis

    # Verify citations
    retrieved_chunks_raw = state.get("retrieved_chunks", [])
    class ChunkProxy:
        def __init__(self, d):
            self.source_type = d.get("source_type", "")
            self.title = d.get("title", "")
            self.content = d.get("content", "")
            self.chunk_id = d.get("chunk_id", "")
            self.doc_id = d.get("doc_id", "")
            self.relevance_score = d.get("relevance_score", 0)
            self.metadata = d.get("metadata", {})

    chunks = [ChunkProxy(c) for c in retrieved_chunks_raw]
    hallucination_result = check_hallucination(diagnosis, chunks)

    # Add hallucination warning if needed
    if hallucination_result.get("has_unverified_citations") and hallucination_result.get("warning_message"):
        final_response += f"\n\n---\n{hallucination_result['warning_message']}"

    # Calculate total latency
    start_time = state.get("start_time", time.time())
    total_latency_ms = int((time.time() - start_time) * 1000)

    # Emit citations and eval preview via SSE
    citations = state.get("citations", [])
    await _send_sse(state.get("streaming_queue"), "citations", {
        "citations": citations[:10],
    })

    safety_score = state.get("safety_score", 1.0)
    await _send_sse(state.get("streaming_queue"), "eval_preview", {
        "safety_score": round(safety_score, 2),
        "latency_ms": total_latency_ms,
        "sources_used": {
            "manuals": sum(1 for c in retrieved_chunks_raw if c.get("source_type") == "manual"),
            "sops": sum(1 for c in retrieved_chunks_raw if c.get("source_type") == "sop"),
            "resolutions": sum(1 for c in retrieved_chunks_raw if c.get("source_type") == "resolution"),
        },
    })

    prompt_version = state.get("prompt_version_used", "fault_diagnosis v1.0.0")

    await _send_sse(state.get("streaming_queue"), "done", {
        "session_id": state["session_id"],
        "prompt_version": prompt_version,
        "total_latency_ms": total_latency_ms,
        "agent_path": state["agent_path"],
    })

    # Trigger async evaluation (non-blocking)
    asyncio.create_task(_trigger_eval(state, final_response, total_latency_ms))

    # Save session to DB
    asyncio.create_task(_save_session(state, final_response))

    return {
        "final_response": final_response,
        "agent_path": state["agent_path"],
    }


async def _trigger_eval(state: AXIOMState, final_response: str, total_latency_ms: int):
    """Trigger async evaluation after response is sent."""
    try:
        from evaluation.evaluator import log_eval_async
        from rag.retriever import RetrievedChunk

        retrieved_chunks_raw = state.get("retrieved_chunks", [])

        class ChunkProxy:
            def __init__(self, d):
                self.source_type = d.get("source_type", "")
                self.title = d.get("title", "")
                self.content = d.get("content", "")
                self.chunk_id = d.get("chunk_id", "")
                self.doc_id = d.get("doc_id", "")
                self.relevance_score = d.get("relevance_score", 0)
                self.metadata = d.get("metadata", {})

        chunks = [ChunkProxy(c) for c in retrieved_chunks_raw]
        source_counts = {
            "manuals": sum(1 for c in retrieved_chunks_raw if c.get("source_type") == "manual"),
            "sops": sum(1 for c in retrieved_chunks_raw if c.get("source_type") == "sop"),
            "resolutions": sum(1 for c in retrieved_chunks_raw if c.get("source_type") == "resolution"),
        }

        prompt_parts = (state.get("prompt_version_used") or "fault_diagnosis v1.0.0").split(" v")
        prompt_name = prompt_parts[0] if prompt_parts else "fault_diagnosis"
        prompt_version = prompt_parts[1] if len(prompt_parts) > 1 else "1.0.0"

        await log_eval_async(
            session_id=state["session_id"],
            query=state["query"],
            response=final_response,
            intent=state.get("intent", "unknown"),
            asset_tag=state.get("asset_tag"),
            alarm_codes=state.get("alarm_codes", []),
            retrieved_chunks=chunks,
            source_counts=source_counts,
            total_latency_ms=total_latency_ms,
            groq_latency_ms=state.get("groq_latency_ms", 0),
            retrieval_latency_ms=state.get("retrieval_latency_ms", 0),
            model_used="llama-3.3-70b-versatile",
            prompt_name=prompt_name,
            prompt_version=prompt_version,
            tokens_in=state.get("tokens_in", 0),
            tokens_out=state.get("tokens_out", 0),
            guardrail_triggered=bool(state.get("safety_prefix")),
            guardrail_type="safety" if state.get("safety_prefix") else None,
            safety_score_override=state.get("safety_score"),
        )
    except Exception as e:
        logger.error(f"Async eval trigger failed: {e}")


async def _save_session(state: AXIOMState, final_response: str):
    """Save diagnosis session to SQLite."""
    try:
        from models.database import SessionLocal
        from models.orm_models import DiagnosisSession

        db = SessionLocal()
        try:
            session = DiagnosisSession(
                session_id=state["session_id"],
                asset_tag=state.get("asset_tag"),
                query=state["query"],
                response=final_response[:5000],  # Truncate for storage
                agent_path=json.dumps(state.get("agent_path", [])),
                citations=json.dumps(state.get("citations", [])[:10]),
                prompt_version=state.get("prompt_version_used", ""),
            )
            db.merge(session)  # Upsert by session_id
            db.commit()
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Session save failed: {e}")


# ─── MAINTENANCE HISTORY NODE (alternative path) ─────────────────────────────

async def maintenance_history_node(state: AXIOMState) -> dict:
    """Return maintenance history for an asset without RAG."""
    state["agent_path"] = state.get("agent_path", []) + ["maintenance_history"]

    asset_tag = state.get("asset_tag")
    if not asset_tag:
        diagnosis = "No asset tag identified. Please specify which equipment you're asking about."
    else:
        from tools.equipment_tools import get_maintenance_history
        from models.database import SessionLocal

        db = SessionLocal()
        try:
            logs = get_maintenance_history(db, asset_tag, limit=10)
        finally:
            db.close()

        if not logs:
            diagnosis = f"No maintenance history found for {asset_tag}."
        else:
            lines = [f"## Maintenance History for {asset_tag}\n"]
            for log in logs[:5]:
                lines.append(f"**{log['log_date']}** — {log['fault_description']}")
                lines.append(f"Root Cause: {log['root_cause_identified']}")
                lines.append(f"Resolved in {log['resolution_time_hours']}h by {log['technician_name']} ({log['technician_level']})")
                if log.get("resolution_rating"):
                    lines.append(f"Rating: {'⭐' * log['resolution_rating']}")
                lines.append("")
            diagnosis = "\n".join(lines)

    # Stream the response
    for word in diagnosis.split(" "):
        await _send_sse(state.get("streaming_queue"), "token", {"text": word + " "})

    return {
        "diagnosis": diagnosis,
        "prompt_version_used": "N/A",
        "agent_path": state["agent_path"],
    }


# ─── CONDITIONAL ROUTING ─────────────────────────────────────────────────────

def route_after_intent(state: AXIOMState) -> str:
    """Route to appropriate subgraph based on classified intent."""
    intent = state.get("intent", "general_question")

    if intent in ("fault_diagnosis", "alarm_lookup"):
        return "alarm_enricher"
    elif intent == "procedure_lookup":
        return "multi_source_retriever"
    elif intent == "maintenance_history":
        return "equipment_resolver_history"
    elif intent == "report_request":
        return "alarm_enricher"
    else:  # general_question
        return "multi_source_retriever"


# ─── BUILD GRAPH ──────────────────────────────────────────────────────────────

def build_axiom_graph():
    """Build and compile the AXIOM StateGraph."""
    workflow = StateGraph(AXIOMState)

    # Add all nodes
    workflow.add_node("intent_classifier", intent_classifier_node)
    workflow.add_node("equipment_resolver", equipment_resolver_node)
    workflow.add_node("equipment_resolver_history", equipment_resolver_node)  # Same node, different path
    workflow.add_node("alarm_enricher", alarm_enricher_node)
    workflow.add_node("multi_source_retriever", multi_source_retriever_node)
    workflow.add_node("safety_guardrail", safety_guardrail_node)
    workflow.add_node("fault_diagnoser", fault_diagnoser_node)
    workflow.add_node("maintenance_history", maintenance_history_node)
    workflow.add_node("response_assembler", response_assembler_node)

    # Set entry point
    workflow.set_entry_point("intent_classifier")

    # Conditional routing after intent classification
    workflow.add_conditional_edges(
        "intent_classifier",
        route_after_intent,
        {
            "alarm_enricher": "alarm_enricher",
            "multi_source_retriever": "multi_source_retriever",
            "equipment_resolver_history": "equipment_resolver_history",
        }
    )

    # Equipment resolver for normal path (after alarm enricher)
    workflow.add_edge("alarm_enricher", "equipment_resolver")
    workflow.add_edge("equipment_resolver", "multi_source_retriever")

    # Multi-source retriever → safety → diagnose
    workflow.add_edge("multi_source_retriever", "safety_guardrail")
    workflow.add_edge("safety_guardrail", "fault_diagnoser")
    workflow.add_edge("fault_diagnoser", "response_assembler")

    # Maintenance history path
    workflow.add_edge("equipment_resolver_history", "maintenance_history")
    workflow.add_edge("maintenance_history", "response_assembler")

    # End
    workflow.add_edge("response_assembler", END)

    return workflow.compile()


# Module-level compiled graph
_graph = None

def get_graph():
    global _graph
    if _graph is None:
        _graph = build_axiom_graph()
    return _graph


async def run_diagnosis(
    session_id: str,
    query: str,
    asset_tag: Optional[str] = None,
    streaming_queue: Any = None,
) -> AXIOMState:
    """Run the full AXIOM diagnosis pipeline."""
    graph = get_graph()

    initial_state: AXIOMState = {
        "session_id": session_id,
        "query": query,
        "asset_tag": asset_tag,
        "alarm_codes": [],
        "intent": "",
        "retrieved_chunks": [],
        "alarm_data": [],
        "equipment_context": {},
        "diagnosis": "",
        "agent_path": [],
        "citations": [],
        "prompt_version_used": "",
        "safety_cleared": False,
        "safety_prefix": "",
        "safety_score": 1.0,
        "final_response": "",
        "streaming_queue": streaming_queue,
        "error": None,
        "start_time": time.time(),
        "retrieval_latency_ms": 0,
        "groq_latency_ms": 0,
        "tokens_in": 0,
        "tokens_out": 0,
    }

    try:
        final_state = await graph.ainvoke(initial_state)
        return final_state
    except Exception as e:
        logger.error(f"Graph execution error for session {session_id}: {e}")
        if streaming_queue:
            await streaming_queue.put({"event": "error", "data": {"message": str(e)}})
            await streaming_queue.put(None)  # Signal completion
        raise
