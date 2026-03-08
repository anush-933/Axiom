"""
Multi-source RAG retriever for AXIOM.
Queries ChromaDB collections: manuals, sops, resolutions simultaneously.
Implements query expansion, metadata filtering, and reranking.
"""

import os
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, List
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    source_type: str          # "manual" | "sop" | "resolution"
    doc_id: str
    chunk_id: str
    content: str
    relevance_score: float
    final_score: float
    metadata: dict = field(default_factory=dict)
    title: str = ""
    verified: bool = False


@dataclass
class RetrievalResult:
    chunks: List[RetrievedChunk]
    query_used: str
    expanded_queries: List[str]
    source_counts: dict
    retrieval_latency_ms: int


_chroma_client = None
_embedding_model = None


def get_chroma_client():
    global _chroma_client
    if _chroma_client is None:
        import chromadb
        chroma_dir = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
        _chroma_client = chromadb.PersistentClient(path=chroma_dir)
    return _chroma_client


def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _embedding_model


async def _expand_query(query: str, equipment_type: str = "") -> List[str]:
    """Use 8B model to generate 2 alternative query phrasings."""
    from utils.groq_client import groq_call
    from prompts.registry import fill_prompt
    try:
        messages = [{"role": "user", "content": fill_prompt(
            "query_expander",
            query=query,
            equipment_type=equipment_type or "industrial equipment"
        )}]
        response = await groq_call("classify", messages, temperature=0.3, max_tokens=300)
        import json
        content = response.choices[0].message.content
        parsed = json.loads(content)
        return parsed.get("alternatives", [])[:2]
    except Exception as e:
        logger.warning(f"Query expansion failed: {e}")
        return []


def _calculate_recency_weight(log_date_str: Optional[str]) -> float:
    if not log_date_str:
        return 1.0
    try:
        log_date = datetime.strptime(str(log_date_str), "%Y-%m-%d")
        age_days = (datetime.now() - log_date).days
        if age_days < 180:
            return 1.2
        elif age_days > 730:
            return 0.8
        return 1.0
    except Exception:
        return 1.0


def _calculate_rating_weight(rating_str: Optional[str]) -> float:
    try:
        rating = float(rating_str or 3)
        if rating >= 4:
            return 1.3
        elif rating <= 2:
            return 0.7
        return 1.0
    except Exception:
        return 1.0


def _query_collection(collection_name: str, query_embedding: list, top_k: int,
                      asset_tag: Optional[str] = None, min_score: float = 0.3) -> List[RetrievedChunk]:
    client = get_chroma_client()
    try:
        collection = client.get_collection(collection_name)
    except Exception:
        logger.warning(f"Collection '{collection_name}' not found.")
        return []

    where_clause = None
    if asset_tag and collection_name == "resolutions":
        where_clause = {"asset_tag": {"$eq": asset_tag}}

    try:
        n_results = min(top_k * 2, max(collection.count(), 1))
        if n_results == 0:
            return []
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where_clause,
            include=["documents", "metadatas", "distances"],
        )
    except Exception as e:
        logger.error(f"ChromaDB query error on '{collection_name}': {e}")
        return []

    chunks = []
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]
    ids = results.get("ids", [[]])[0]

    for doc, meta, dist, chunk_id in zip(documents, metadatas, distances, ids):
        relevance_score = max(0.0, 1.0 - (dist / 2.0))
        if relevance_score < min_score:
            continue

        if collection_name == "manuals":
            title = f"{meta.get('asset_type', '')} Manual — {meta.get('chapter', '')}"
        elif collection_name == "sops":
            title = meta.get("title", chunk_id)
        else:
            title = f"Resolution Log #{meta.get('log_id', chunk_id)} — {meta.get('asset_tag', '')}"

        source_type_map = {"manuals": "manual", "sops": "sop", "resolutions": "resolution"}
        chunk = RetrievedChunk(
            source_type=source_type_map.get(collection_name, collection_name),
            doc_id=meta.get("doc_id", meta.get("sop_id", meta.get("log_id", chunk_id))),
            chunk_id=chunk_id,
            content=doc,
            relevance_score=relevance_score,
            final_score=relevance_score,
            metadata=dict(meta),
            title=title,
            verified=True,
        )
        chunks.append(chunk)

    return chunks


def _rerank_chunks(chunks: List[RetrievedChunk]) -> List[RetrievedChunk]:
    for chunk in chunks:
        base = chunk.relevance_score
        if chunk.source_type == "resolution":
            recency_w = _calculate_recency_weight(chunk.metadata.get("log_date"))
            rating_w = _calculate_rating_weight(chunk.metadata.get("resolution_rating"))
            chunk.final_score = base * recency_w * rating_w
        elif chunk.source_type == "sop" and chunk.metadata.get("safety_critical", "False") == "True":
            chunk.final_score = base * 1.1
        else:
            chunk.final_score = base
    return sorted(chunks, key=lambda c: c.final_score, reverse=True)


def _deduplicate_chunks(chunks: List[RetrievedChunk]) -> List[RetrievedChunk]:
    seen = {}
    for chunk in chunks:
        if chunk.chunk_id not in seen or chunk.final_score > seen[chunk.chunk_id].final_score:
            seen[chunk.chunk_id] = chunk
    return list(seen.values())


async def retrieve_multi_source(
    query: str,
    asset_tag: Optional[str] = None,
    top_k_per_source: int = 4,
    rerank: bool = True,
    equipment_type: str = "",
) -> RetrievalResult:
    import time
    start_time = time.time()

    model = get_embedding_model()
    expanded = await _expand_query(query, equipment_type)
    all_queries = [query] + expanded
    embeddings = model.encode(all_queries).tolist()

    all_chunks: List[RetrievedChunk] = []
    for q_embedding in embeddings:
        for collection_name in ["manuals", "sops", "resolutions"]:
            chunks = _query_collection(
                collection_name=collection_name,
                query_embedding=q_embedding,
                top_k=top_k_per_source,
                asset_tag=asset_tag,
                min_score=0.3,
            )
            all_chunks.extend(chunks)

    all_chunks = _deduplicate_chunks(all_chunks)
    if rerank:
        all_chunks = _rerank_chunks(all_chunks)

    by_source = {"manual": [], "sop": [], "resolution": []}
    for chunk in all_chunks:
        src = chunk.source_type
        if src in by_source:
            by_source[src].append(chunk)

    final_chunks = []
    for source_chunks in by_source.values():
        final_chunks.extend(source_chunks[:4])

    final_chunks = sorted(final_chunks, key=lambda c: c.final_score, reverse=True)[:12]

    source_counts = {
        "manuals": sum(1 for c in final_chunks if c.source_type == "manual"),
        "sops": sum(1 for c in final_chunks if c.source_type == "sop"),
        "resolutions": sum(1 for c in final_chunks if c.source_type == "resolution"),
    }

    latency_ms = int((time.time() - start_time) * 1000)
    return RetrievalResult(
        chunks=final_chunks,
        query_used=query,
        expanded_queries=expanded,
        source_counts=source_counts,
        retrieval_latency_ms=latency_ms,
    )


async def search_knowledge(
    query: str,
    sources: List[str] = None,
    asset_tag: Optional[str] = None,
    top_k: int = 10,
) -> List[RetrievedChunk]:
    if sources is None:
        sources = ["manuals", "sops", "resolutions"]

    model = get_embedding_model()
    embedding = model.encode([query]).tolist()[0]

    all_chunks = []
    for source in sources:
        chunks = _query_collection(
            collection_name=source,
            query_embedding=embedding,
            top_k=top_k,
            asset_tag=asset_tag,
            min_score=0.2,
        )
        all_chunks.extend(chunks)

    all_chunks = _deduplicate_chunks(all_chunks)
    all_chunks = _rerank_chunks(all_chunks)
    return all_chunks[:top_k]


def verify_citation(source_type: str, doc_id: str) -> bool:
    client = get_chroma_client()
    source_to_collection = {"manual": "manuals", "sop": "sops", "resolution": "resolutions"}
    collection_name = source_to_collection.get(source_type.lower())
    if not collection_name:
        return False
    try:
        collection = client.get_collection(collection_name)
        results = collection.get(ids=[doc_id])
        return len(results.get("ids", [])) > 0
    except Exception:
        return False
