"""Evaluation and feedback API routes."""

import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from models.database import get_db
from models.schemas import FeedbackRequest
from api.auth import verify_token

router = APIRouter(prefix="/api", tags=["evaluation"])
logger = logging.getLogger(__name__)


@router.get("/eval/summary")
def get_eval_summary(
    days: int = 7,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from evaluation.evaluator import get_eval_summary
    return get_eval_summary(db, days=days)


@router.get("/eval/trends")
def get_eval_trends(
    days: int = 30,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from evaluation.evaluator import get_eval_trends
    return get_eval_trends(db, days=days)


@router.get("/eval/prompt-performance")
def get_prompt_performance(
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import PromptPerformance
    perfs = db.query(PromptPerformance).order_by(
        PromptPerformance.prompt_name,
        PromptPerformance.version,
    ).all()
    return [
        {
            "prompt_name": p.prompt_name,
            "version": p.version,
            "avg_faithfulness": round(p.avg_faithfulness or 0, 3),
            "avg_rating": round(p.avg_rating, 2) if p.avg_rating else None,
            "avg_latency_ms": round(p.avg_latency_ms or 0, 0),
            "sample_count": p.sample_count,
            "is_active": p.is_active,
            "updated_at": str(p.updated_at) if p.updated_at else None,
        }
        for p in perfs
    ]


@router.get("/eval/worst-sessions")
def get_worst_sessions(
    limit: int = 10,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import EvalLog
    from sqlalchemy import or_

    worst = (
        db.query(EvalLog)
        .filter(
            or_(
                EvalLog.technician_feedback <= 2,
                EvalLog.faithfulness_score < 0.5,
            )
        )
        .order_by(EvalLog.timestamp.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "session_id": e.session_id,
            "timestamp": str(e.timestamp),
            "intent": e.intent_classified,
            "asset_tag": e.asset_tag,
            "faithfulness_score": e.faithfulness_score,
            "technician_feedback": e.technician_feedback,
            "user_comment": e.user_comment,
        }
        for e in worst
    ]


@router.get("/eval/logs")
def get_eval_logs(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import EvalLog
    offset = (page - 1) * page_size
    total = db.query(EvalLog).count()
    logs = (
        db.query(EvalLog)
        .order_by(EvalLog.timestamp.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": e.id,
                "session_id": e.session_id,
                "timestamp": str(e.timestamp),
                "intent_classified": e.intent_classified,
                "asset_tag": e.asset_tag,
                "faithfulness_score": e.faithfulness_score,
                "safety_score": e.safety_score,
                "answer_completeness": e.answer_completeness,
                "latency_ms": e.latency_ms,
                "prompt_name": e.prompt_name,
                "prompt_version": e.prompt_version,
                "technician_feedback": e.technician_feedback,
                "was_helpful": e.was_helpful,
                "guardrail_triggered": e.guardrail_triggered,
            }
            for e in logs
        ],
    }


@router.post("/feedback/{session_id}")
async def submit_feedback(
    session_id: str,
    req: FeedbackRequest,
    token_data: dict = Depends(verify_token),
):
    from evaluation.evaluator import process_feedback
    await process_feedback(
        session_id=session_id,
        rating=req.rating,
        was_helpful=req.was_helpful,
        comment=req.comment,
    )
    return {"status": "ok", "session_id": session_id}


@router.get("/usage/today")
def get_usage_today(
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import ApiUsage
    from datetime import datetime

    today = datetime.utcnow().strftime("%Y-%m-%d")
    logs = db.query(ApiUsage).filter(
        ApiUsage.timestamp >= today
    ).all()

    by_model = {}
    for log in logs:
        model = log.model or "unknown"
        if model not in by_model:
            by_model[model] = {"requests": 0, "tokens_in": 0, "tokens_out": 0}
        by_model[model]["requests"] += 1
        by_model[model]["tokens_in"] += log.tokens_in or 0
        by_model[model]["tokens_out"] += log.tokens_out or 0

    limits = {
        "llama-3.3-70b-versatile": 6000,
        "llama-3.1-8b-instant": 14400,
    }

    return {
        "date": today,
        "usage": {
            model: {
                **usage,
                "daily_limit": limits.get(model, 6000),
                "remaining": limits.get(model, 6000) - usage["requests"],
            }
            for model, usage in by_model.items()
        }
    }
