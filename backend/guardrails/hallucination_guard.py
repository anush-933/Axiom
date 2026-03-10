"""Hallucination guard for AXIOM. Verifies citations against ChromaDB."""

import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

CITATION_PATTERNS = [
    re.compile(r'\[Manual:\s*([^\]]+)\]'),
    re.compile(r'\[SOP:\s*([^\]]+)\]'),
    re.compile(r'\[Log:\s*#?(\d+)\]'),
    re.compile(r'\[Alarm:\s*([^\]]+)\]'),
]


def extract_citations_from_response(response_text: str) -> list:
    citations = []
    for pattern in CITATION_PATTERNS:
        for match in pattern.finditer(response_text):
            ref = match.group(1).strip()
            full_match = match.group(0)
            if "[Manual:" in full_match:
                citations.append({"type": "manual", "ref": ref, "raw": full_match})
            elif "[SOP:" in full_match:
                citations.append({"type": "sop", "ref": ref, "raw": full_match})
            elif "[Log:" in full_match:
                citations.append({"type": "resolution", "ref": f"RES-{ref}", "raw": full_match})
            elif "[Alarm:" in full_match:
                citations.append({"type": "alarm", "ref": ref, "raw": full_match})
    return citations


def verify_citations_against_retrieved(citations: list, retrieved_chunks: list) -> list:
    retrieved_doc_ids = set()
    retrieved_titles = set()
    for chunk in retrieved_chunks:
        retrieved_doc_ids.add(getattr(chunk, 'chunk_id', ''))
        retrieved_doc_ids.add(getattr(chunk, 'doc_id', ''))
        retrieved_titles.add(getattr(chunk, 'title', '').lower())
        for val in (getattr(chunk, 'metadata', {}) or {}).values():
            if isinstance(val, str):
                retrieved_doc_ids.add(val)

    verified_citations = []
    for citation in citations:
        ref_lower = citation["ref"].lower()
        verified = (
            citation["ref"] in retrieved_doc_ids
            or any(ref_lower in title for title in retrieved_titles)
            or any(ref_lower in doc_id.lower() for doc_id in retrieved_doc_ids if doc_id)
        )
        verified_citations.append({**citation, "verified": verified})

    return verified_citations


def check_hallucination(response_text: str, retrieved_chunks: list) -> dict:
    citations = extract_citations_from_response(response_text)
    if not citations:
        return {"has_unverified_citations": False, "citations": [], "warning_message": None, "groundedness_score": 1.0}

    verified_citations = verify_citations_against_retrieved(citations, retrieved_chunks)
    unverified = [c for c in verified_citations if not c["verified"] and c["type"] != "alarm"]
    groundedness_score = (len(verified_citations) - len(unverified)) / len(verified_citations) if verified_citations else 1.0

    warning_message = None
    if unverified:
        warning_message = f"⚠️ Some citations ({len(unverified)}) could not be verified against the retrieved knowledge base."

    return {
        "has_unverified_citations": len(unverified) > 0,
        "citations": verified_citations,
        "warning_message": warning_message,
        "groundedness_score": groundedness_score,
    }
