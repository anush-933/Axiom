"""
Diagnostic chat API with SSE streaming.
POST /api/diagnose/stream → SSE stream of agent events + diagnosis tokens.
"""

import asyncio
import json
import logging
import uuid
from typing import Optional, AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from models.database import get_db
from models.schemas import DiagnoseRequest
from api.auth import verify_token

router = APIRouter(prefix="/api/diagnose", tags=["diagnose"])
logger = logging.getLogger(__name__)


async def _sse_generator(queue: asyncio.Queue) -> AsyncGenerator[str, None]:
    """Convert queue events to SSE-formatted strings."""
    while True:
        try:
            item = await asyncio.wait_for(queue.get(), timeout=120.0)
            if item is None:
                yield "event: done\ndata: {}\n\n"
                break
            event_type = item.get("event", "message")
            data = json.dumps(item.get("data", {}))
            yield f"event: {event_type}\ndata: {data}\n\n"
        except asyncio.TimeoutError:
            yield "event: heartbeat\ndata: {}\n\n"
        except Exception as e:
            logger.error(f"SSE generator error: {e}")
            yield f"event: error\ndata: {json.dumps({'message': str(e)})}\n\n"
            break


@router.post("/stream")
async def diagnose_stream(
    req: DiagnoseRequest,
    token_data: dict = Depends(verify_token),
):
    """SSE streaming endpoint for real-time diagnosis."""
    from agents.graph import run_diagnosis

    session_id = req.session_id or str(uuid.uuid4())
    queue: asyncio.Queue = asyncio.Queue(maxsize=200)

    async def run_and_close():
        try:
            await run_diagnosis(
                session_id=session_id,
                query=req.query,
                asset_tag=req.asset_tag,
                streaming_queue=queue,
            )
        except Exception as e:
            logger.error(f"Diagnosis pipeline error: {e}")
            await queue.put({"event": "error", "data": {"message": str(e)}})
        finally:
            await queue.put(None)

    asyncio.create_task(run_and_close())

    return StreamingResponse(
        _sse_generator(queue),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/history/{session_id}")
def get_session_history(
    session_id: str,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import DiagnosisSession
    session = db.query(DiagnosisSession).filter(
        DiagnosisSession.session_id == session_id
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session.session_id,
        "asset_tag": session.asset_tag,
        "query": session.query,
        "response": session.response,
        "agent_path": json.loads(session.agent_path) if session.agent_path else [],
        "citations": json.loads(session.citations) if session.citations else [],
        "prompt_version": session.prompt_version,
        "created_at": str(session.created_at),
    }


@router.get("/sessions")
def list_sessions(
    limit: int = 20,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import DiagnosisSession
    sessions = db.query(DiagnosisSession).order_by(
        DiagnosisSession.created_at.desc()
    ).limit(limit).all()
    return [
        {
            "session_id": s.session_id,
            "asset_tag": s.asset_tag,
            "query_preview": s.query[:100] if s.query else "",
            "created_at": str(s.created_at),
            "prompt_version": s.prompt_version,
        }
        for s in sessions
    ]
