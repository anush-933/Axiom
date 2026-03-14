"""RCA Report generation routes."""

import json
import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from models.database import get_db
from models.schemas import RCAReportRequest
from api.auth import verify_token

router = APIRouter(prefix="/api/reports", tags=["reports"])
logger = logging.getLogger(__name__)


@router.post("/rca")
async def generate_rca_report(
    req: RCAReportRequest,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import DiagnosisSession, Report, Equipment
    from utils.groq_client import groq_call
    from prompts.registry import fill_prompt

    session = db.query(DiagnosisSession).filter(
        DiagnosisSession.session_id == req.session_id
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    equipment = None
    if session.asset_tag:
        equipment = db.query(Equipment).filter(
            Equipment.asset_tag == session.asset_tag
        ).first()

    equipment_name = equipment.name if equipment else "Unknown Equipment"

    messages = [{
        "role": "user",
        "content": fill_prompt(
            "report_generator",
            asset_tag=session.asset_tag or "N/A",
            equipment_name=equipment_name,
            report_date=datetime.now().strftime("%Y-%m-%d %H:%M"),
            technician_info=f"User: {token_data['sub']} ({token_data['role']})",
            session_id=req.session_id,
            query=session.query,
            diagnosis=session.response[:3000] if session.response else "",
            citations=session.citations or "[]",
            alarm_data="See session diagnosis for alarm details.",
        )
    }]

    try:
        response = await groq_call("report", messages, temperature=0.1, max_tokens=3000)
        report_content = response.choices[0].message.content
    except Exception as e:
        logger.error(f"Report generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")

    # Save report
    report = Report(
        session_id=req.session_id,
        asset_tag=session.asset_tag,
        title=f"RCA Report — {session.asset_tag or 'General'} — {datetime.now().strftime('%Y-%m-%d')}",
        content=report_content,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return {
        "id": report.id,
        "session_id": report.session_id,
        "asset_tag": report.asset_tag,
        "title": report.title,
        "content": report.content,
        "created_at": str(report.created_at),
    }


@router.get("")
def list_reports(
    limit: int = 20,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import Report
    reports = db.query(Report).order_by(Report.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "asset_tag": r.asset_tag,
            "title": r.title,
            "created_at": str(r.created_at),
        }
        for r in reports
    ]


@router.get("/{report_id}")
def get_report(
    report_id: int,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import Report
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "id": report.id,
        "session_id": report.session_id,
        "asset_tag": report.asset_tag,
        "title": report.title,
        "content": report.content,
        "created_at": str(report.created_at),
    }
