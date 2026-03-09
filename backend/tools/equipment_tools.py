"""Tool functions for equipment data retrieval from SQLite. Pure Python, no LLM."""

import json
import logging
from typing import Optional
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def get_equipment_by_tag(db: Session, asset_tag: str) -> Optional[dict]:
    from models.orm_models import Equipment
    eq = db.query(Equipment).filter(Equipment.asset_tag == asset_tag).first()
    if not eq:
        return None
    return {
        "asset_tag": eq.asset_tag, "name": eq.name, "manufacturer": eq.manufacturer,
        "model_number": eq.model_number, "location": eq.location,
        "install_date": eq.install_date, "last_pm_date": eq.last_pm_date,
        "criticality": eq.criticality, "status": eq.status,
    }


def fuzzy_match_equipment(db: Session, query_text: str) -> Optional[dict]:
    from models.orm_models import Equipment
    all_equipment = db.query(Equipment).all()
    query_lower = query_text.lower()
    for eq in all_equipment:
        if eq.asset_tag.lower() in query_lower:
            return get_equipment_by_tag(db, eq.asset_tag)
    keywords = {
        "CNC": ["cnc", "milling", "turning", "lathe"],
        "CONV": ["conveyor", "belt feeder", "transfer belt"],
        "PRESS": ["hydraulic press", "stamping press", "forging press"],
        "PUMP": ["pump", "centrifugal"],
        "PLC": ["plc", "control panel", "scada"],
    }
    for eq_type, terms in keywords.items():
        if any(term in query_lower for term in terms):
            match = db.query(Equipment).filter(Equipment.asset_tag.like(f"{eq_type[:4]}%")).first()
            if match:
                return get_equipment_by_tag(db, match.asset_tag)
    return None


def get_alarm_by_code(db: Session, alarm_code: str) -> Optional[dict]:
    from models.orm_models import AlarmCode
    alarm = db.query(AlarmCode).filter(AlarmCode.alarm_code == alarm_code).first()
    if not alarm:
        return None
    return {
        "id": alarm.id, "asset_tag": alarm.asset_tag, "alarm_code": alarm.alarm_code,
        "severity": alarm.severity, "short_description": alarm.short_description,
        "likely_causes": json.loads(alarm.likely_causes) if alarm.likely_causes else [],
        "immediate_actions": json.loads(alarm.immediate_actions) if alarm.immediate_actions else [],
        "requires_expert": alarm.requires_expert,
        "related_alarm_codes": json.loads(alarm.related_alarm_codes) if alarm.related_alarm_codes else [],
    }


def enrich_alarm_codes(db: Session, alarm_codes: list) -> list:
    results = []
    for code in alarm_codes:
        alarm_data = get_alarm_by_code(db, code)
        if alarm_data:
            results.append(alarm_data)
        else:
            results.append({
                "alarm_code": code, "severity": "unknown",
                "short_description": "Alarm code not found in database",
                "likely_causes": [], "immediate_actions": ["Check equipment manual for this alarm code"],
                "requires_expert": True, "related_alarm_codes": [],
            })
    return results


def get_maintenance_history(db: Session, asset_tag: str, limit: int = 20) -> list:
    from models.orm_models import MaintenanceLog
    logs = db.query(MaintenanceLog).filter(MaintenanceLog.asset_tag == asset_tag).order_by(MaintenanceLog.log_date.desc()).limit(limit).all()
    return [
        {
            "id": log.id, "asset_tag": log.asset_tag, "log_date": log.log_date,
            "technician_name": log.technician_name, "technician_level": log.technician_level,
            "fault_description": log.fault_description,
            "alarm_codes_triggered": json.loads(log.alarm_codes_triggered) if log.alarm_codes_triggered else [],
            "root_cause_identified": log.root_cause_identified,
            "resolution_steps": log.resolution_steps,
            "parts_replaced": json.loads(log.parts_replaced) if log.parts_replaced else [],
            "resolution_time_hours": log.resolution_time_hours, "was_resolved": log.was_resolved,
            "required_escalation": log.required_escalation, "resolution_rating": log.resolution_rating,
        }
        for log in logs
    ]


def format_equipment_context(equipment: Optional[dict]) -> str:
    if not equipment:
        return "No specific equipment identified. Providing general industrial guidance."
    return (
        f"Asset Tag: {equipment['asset_tag']}\n"
        f"Name: {equipment['name']}\n"
        f"Manufacturer: {equipment['manufacturer']} | Model: {equipment['model_number']}\n"
        f"Location: {equipment['location']}\n"
        f"Criticality: {equipment['criticality'].upper()}\n"
        f"Status: {equipment['status']}\n"
        f"Installed: {equipment['install_date']} | Last PM: {equipment['last_pm_date']}"
    )


def format_alarm_data(alarm_list: list) -> str:
    if not alarm_list:
        return "No alarm codes provided or found in database."
    lines = []
    for alarm in alarm_list:
        lines.append(f"\nAlarm: {alarm['alarm_code']} | Severity: {alarm['severity'].upper()}")
        lines.append(f"Description: {alarm['short_description']}")
        if alarm.get("likely_causes"):
            lines.append(f"Likely Causes: {'; '.join(alarm['likely_causes'][:3])}")
        if alarm.get("immediate_actions"):
            lines.append(f"Immediate Actions: {'; '.join(alarm['immediate_actions'][:3])}")
        if alarm.get("requires_expert"):
            lines.append("⚠️ REQUIRES EXPERT TECHNICIAN")
    return "\n".join(lines)


def format_retrieved_chunks(chunks: list, source_type: str) -> str:
    filtered = [c for c in chunks if getattr(c, 'source_type', '') == source_type]
    if not filtered:
        return f"No {source_type} documents retrieved."
    lines = []
    for i, chunk in enumerate(filtered[:4], 1):
        title = getattr(chunk, 'title', '')
        score = getattr(chunk, 'relevance_score', 0)
        content = getattr(chunk, 'content', '')
        lines.append(f"\n[{source_type.upper()} {i}] {title} (relevance: {score:.2f})")
        lines.append(content[:600])
    return "\n".join(lines)
