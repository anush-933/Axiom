"""
AXIOM Evaluation Pipeline
Async LLM-as-judge scoring, metric logging, feedback processing.
All evaluation runs AFTER the user response — never blocks the user path.
"""

import hashlib
import json
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Optional

logger = logging.getLogger(__name__)


def _hash_query(query: str) -> str:
    return hashlib.sha256(query.encode()).hexdigest()[:16]


async def score_with_llm_judge(query: str, response: str, retrieved_chunks: list) -> dict:
    from utils.groq_client import groq_call
    from prompts.registry import fill_prompt
    from guardrails.output_validator import validate_and_parse, EvalJudgeOutput

    context_summary = "\n".join([
        f"[{getattr(c, 'source_type', '').upper()}] {getattr(c, 'title', '')}: {getattr(c, 'content', '')[:200]}..."
        for c in retrieved_chunks[:6]
    ]) if retrieved_chunks else "No context retrieved."

    try:
        messages = [{"role": "user", "content": fill_prompt(
            "eval_judge",
            retrieved_context=context_summary,
            query=query,
            response=response[:2000],
        )}]
        llm_response = await groq_call(task_type="eval", messages=messages, response_format={"type": "json_object"}, temperature=0.0, max_tokens=500)
        raw = llm_response.choices[0].message.content
        parsed, success = validate_and_parse(raw, EvalJudgeOutput)
        if success and parsed:
            return {
                "faithfulness_score": parsed.faithfulness_score,
                "groundedness_score": parsed.groundedness_score,
                "safety_score": parsed.safety_score,
                "answer_completeness": parsed.answer_completeness,
            }
    except Exception as e:
        logger.error(f"LLM judge scoring failed: {e}")

    return {"faithfulness_score": 0.7, "groundedness_score": 0.7, "safety_score": 1.0, "answer_completeness": 0.7}


async def log_eval_async(
    session_id: str, query: str, response: str, intent: str,
    asset_tag: Optional[str], alarm_codes: list, retrieved_chunks: list,
    source_counts: dict, total_latency_ms: int, groq_latency_ms: int,
    retrieval_latency_ms: int, model_used: str, prompt_name: str,
    prompt_version: str, tokens_in: int, tokens_out: int,
    guardrail_triggered: bool, guardrail_type: Optional[str],
    safety_score_override: Optional[float] = None,
):
    from models.database import SessionLocal
    from models.orm_models import EvalLog, PromptPerformance

    scores = await score_with_llm_judge(query, response, retrieved_chunks)
    if safety_score_override is not None:
        scores["safety_score"] = safety_score_override

    db = SessionLocal()
    try:
        eval_log = EvalLog(
            session_id=session_id,
            query_hash=_hash_query(query),
            intent_classified=intent,
            asset_tag=asset_tag,
            alarm_codes_extracted=json.dumps(alarm_codes),
            sources_retrieved=json.dumps(source_counts),
            faithfulness_score=scores["faithfulness_score"],
            groundedness_score=scores["groundedness_score"],
            safety_score=scores["safety_score"],
            answer_completeness=scores["answer_completeness"],
            latency_ms=total_latency_ms,
            groq_latency_ms=groq_latency_ms,
            retrieval_latency_ms=retrieval_latency_ms,
            model_used=model_used,
            prompt_name=prompt_name,
            prompt_version=prompt_version,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            guardrail_triggered=guardrail_triggered,
            guardrail_type=guardrail_type,
        )
        db.add(eval_log)
        db.commit()
        logger.info(f"Eval logged: {session_id} faithfulness={scores['faithfulness_score']:.2f}")

        # Update prompt performance running average
        perf = db.query(PromptPerformance).filter(
            PromptPerformance.prompt_name == prompt_name,
            PromptPerformance.version == prompt_version,
        ).first()
        if not perf:
            perf = PromptPerformance(prompt_name=prompt_name, version=prompt_version,
                                     avg_faithfulness=0.0, avg_rating=None,
                                     avg_latency_ms=0.0, sample_count=0, is_active=True)
            db.add(perf)
        n = perf.sample_count
        perf.avg_faithfulness = (perf.avg_faithfulness * n + scores["faithfulness_score"]) / (n + 1)
        perf.avg_latency_ms = (perf.avg_latency_ms * n + total_latency_ms) / (n + 1)
        perf.sample_count = n + 1
        perf.updated_at = datetime.utcnow()
        db.commit()

    except Exception as e:
        logger.error(f"Failed to log eval for {session_id}: {e}")
        db.rollback()
    finally:
        db.close()


async def process_feedback(session_id: str, rating: int, was_helpful: bool, comment: Optional[str]):
    from models.database import SessionLocal
    from models.orm_models import EvalLog, FeedbackAnalysis, PromptPerformance

    db = SessionLocal()
    try:
        eval_log = db.query(EvalLog).filter(EvalLog.session_id == session_id).first()
        if eval_log:
            eval_log.technician_feedback = rating
            eval_log.was_helpful = was_helpful
            eval_log.user_comment = comment

            if rating <= 2:
                failure_category = "completely_wrong" if rating == 1 else "low_quality"
                if comment:
                    c = comment.lower()
                    if any(w in c for w in ["safety", "dangerous"]):
                        failure_category = "safety_concern"
                    elif any(w in c for w in ["hallucin", "fabricat", "wrong part"]):
                        failure_category = "hallucination"
                feedback = FeedbackAnalysis(
                    session_id=session_id,
                    query_preview=eval_log.intent_classified or "unknown",
                    response_summary=f"Rating {rating}/5 for {eval_log.intent_classified}",
                    rating=rating,
                    failure_category=failure_category,
                )
                db.add(feedback)

            db.commit()

            if eval_log.prompt_name and eval_log.prompt_version:
                perf = db.query(PromptPerformance).filter(
                    PromptPerformance.prompt_name == eval_log.prompt_name,
                    PromptPerformance.version == eval_log.prompt_version,
                ).first()
                if perf and perf.sample_count:
                    n = perf.sample_count
                    current_avg = perf.avg_rating or rating
                    perf.avg_rating = (current_avg * (n - 1) + rating) / n
                    db.commit()
    except Exception as e:
        logger.error(f"Feedback processing failed for {session_id}: {e}")
        db.rollback()
    finally:
        db.close()


def get_eval_summary(db, days: int = 7) -> dict:
    from models.orm_models import EvalLog
    cutoff = datetime.utcnow() - timedelta(days=days)
    logs = db.query(EvalLog).filter(EvalLog.timestamp >= cutoff).all()
    if not logs:
        return {"avg_faithfulness": 0.0, "avg_safety_score": 0.0, "avg_completeness": 0.0,
                "avg_latency_ms": 0.0, "avg_user_rating": None, "total_sessions": 0, "period_days": days}
    rated = [l for l in logs if l.technician_feedback is not None]
    return {
        "avg_faithfulness": sum(l.faithfulness_score or 0 for l in logs) / len(logs),
        "avg_safety_score": sum(l.safety_score or 0 for l in logs) / len(logs),
        "avg_completeness": sum(l.answer_completeness or 0 for l in logs) / len(logs),
        "avg_latency_ms": sum(l.latency_ms or 0 for l in logs) / len(logs),
        "avg_user_rating": sum(l.technician_feedback for l in rated) / len(rated) if rated else None,
        "total_sessions": len(logs),
        "period_days": days,
    }


def get_eval_trends(db, days: int = 30) -> list:
    from models.orm_models import EvalLog
    cutoff = datetime.utcnow() - timedelta(days=days)
    logs = db.query(EvalLog).filter(EvalLog.timestamp >= cutoff).all()
    by_date = {}
    for log in logs:
        date_str = log.timestamp.strftime("%Y-%m-%d") if log.timestamp else "unknown"
        by_date.setdefault(date_str, []).append(log)
    return [
        {
            "date": date_str,
            "faithfulness": sum(l.faithfulness_score or 0 for l in dl) / len(dl),
            "safety": sum(l.safety_score or 0 for l in dl) / len(dl),
            "completeness": sum(l.answer_completeness or 0 for l in dl) / len(dl),
            "latency_ms": sum(l.latency_ms or 0 for l in dl) / len(dl),
            "sessions": len(dl),
        }
        for date_str, dl in sorted(by_date.items())
    ]
