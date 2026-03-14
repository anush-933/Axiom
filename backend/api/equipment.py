"""Equipment, alarms, and maintenance log routes."""

import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from models.database import get_db
from api.auth import verify_token

router = APIRouter(tags=["equipment"])
logger = logging.getLogger(__name__)


@router.get("/api/equipment")
def list_equipment(
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import Equipment
    equipment = db.query(Equipment).all()
    return [
        {
            "id": e.id,
            "asset_tag": e.asset_tag,
            "name": e.name,
            "manufacturer": e.manufacturer,
            "model_number": e.model_number,
            "location": e.location,
            "install_date": e.install_date,
            "last_pm_date": e.last_pm_date,
            "criticality": e.criticality,
            "status": e.status,
        }
        for e in equipment
    ]


@router.get("/api/equipment/{asset_tag}")
def get_equipment_detail(
    asset_tag: str,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import Equipment, AlarmCode, MaintenanceLog
    eq = db.query(Equipment).filter(Equipment.asset_tag == asset_tag).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found")

    recent_alarms = db.query(AlarmCode).filter(AlarmCode.asset_tag == asset_tag).limit(10).all()
    recent_logs = db.query(MaintenanceLog).filter(
        MaintenanceLog.asset_tag == asset_tag
    ).order_by(MaintenanceLog.log_date.desc()).limit(5).all()

    return {
        "asset_tag": eq.asset_tag,
        "name": eq.name,
        "manufacturer": eq.manufacturer,
        "model_number": eq.model_number,
        "location": eq.location,
        "install_date": eq.install_date,
        "last_pm_date": eq.last_pm_date,
        "criticality": eq.criticality,
        "status": eq.status,
        "alarm_count": len(recent_alarms),
        "recent_alarms": [
            {"code": a.alarm_code, "severity": a.severity, "description": a.short_description}
            for a in recent_alarms[:5]
        ],
        "recent_logs": [
            {
                "id": l.id,
                "log_date": l.log_date,
                "fault_description": l.fault_description[:100],
                "was_resolved": l.was_resolved,
                "resolution_rating": l.resolution_rating,
            }
            for l in recent_logs
        ],
    }


@router.get("/api/alarms/{code}")
def get_alarm_detail(
    code: str,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import AlarmCode
    alarm = db.query(AlarmCode).filter(AlarmCode.alarm_code == code).first()
    if not alarm:
        raise HTTPException(status_code=404, detail="Alarm code not found")
    return {
        "id": alarm.id,
        "asset_tag": alarm.asset_tag,
        "alarm_code": alarm.alarm_code,
        "severity": alarm.severity,
        "short_description": alarm.short_description,
        "likely_causes": json.loads(alarm.likely_causes) if alarm.likely_causes else [],
        "immediate_actions": json.loads(alarm.immediate_actions) if alarm.immediate_actions else [],
        "requires_expert": alarm.requires_expert,
        "related_alarm_codes": json.loads(alarm.related_alarm_codes) if alarm.related_alarm_codes else [],
    }


@router.get("/api/alarms/search")
def search_alarms(
    q: str = Query(..., min_length=2),
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import AlarmCode
    alarms = db.query(AlarmCode).filter(
        AlarmCode.short_description.ilike(f"%{q}%")
    ).limit(20).all()
    return [
        {
            "alarm_code": a.alarm_code,
            "asset_tag": a.asset_tag,
            "severity": a.severity,
            "short_description": a.short_description,
        }
        for a in alarms
    ]


@router.get("/api/logs/{asset_tag}")
def get_maintenance_logs(
    asset_tag: str,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_token),
):
    from models.orm_models import MaintenanceLog
    offset = (page - 1) * page_size
    total = db.query(MaintenanceLog).filter(MaintenanceLog.asset_tag == asset_tag).count()
    logs = (
        db.query(MaintenanceLog)
        .filter(MaintenanceLog.asset_tag == asset_tag)
        .order_by(MaintenanceLog.log_date.desc())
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
                "id": l.id,
                "asset_tag": l.asset_tag,
                "log_date": l.log_date,
                "technician_name": l.technician_name,
                "technician_level": l.technician_level,
                "fault_description": l.fault_description,
                "alarm_codes_triggered": json.loads(l.alarm_codes_triggered) if l.alarm_codes_triggered else [],
                "root_cause_identified": l.root_cause_identified,
                "resolution_steps": l.resolution_steps,
                "parts_replaced": json.loads(l.parts_replaced) if l.parts_replaced else [],
                "resolution_time_hours": l.resolution_time_hours,
                "was_resolved": l.was_resolved,
                "required_escalation": l.required_escalation,
                "resolution_rating": l.resolution_rating,
            }
            for l in logs
        ],
    }


@router.get("/api/knowledge/search")
async def search_knowledge(
    q: str = Query(..., min_length=2),
    sources: str = "manuals,sops,resolutions",
    asset_tag: str = None,
    token_data: dict = Depends(verify_token),
):
    from rag.retriever import search_knowledge as rag_search
    source_list = [s.strip() for s in sources.split(",")]
    chunks = await rag_search(query=q, sources=source_list, asset_tag=asset_tag, top_k=10)
    return [
        {
            "source_type": c.source_type,
            "doc_id": c.doc_id,
            "title": c.title,
            "content": c.content[:500],
            "relevance_score": round(c.relevance_score, 3),
            "metadata": c.metadata,
        }
        for c in chunks
    ]
