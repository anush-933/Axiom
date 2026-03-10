"""Safety guardrail for AXIOM."""

import json
import logging
from typing import Optional
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

SAFETY_KEYWORDS = {
    "high_voltage": ["high voltage", "480v", "480 volt", "energized", "live wire", "electrical panel", "arc flash", "lockout tagout", "loto", "de-energize"],
    "pressurized": ["pressurized", "hydraulic pressure", "pneumatic", "compressed air", "steam", "accumulator", "pressure relief"],
    "confined_space": ["confined space", "tank entry", "pit", "vessel entry", "manhole"],
    "chemical": ["chemical", "coolant disposal", "hydraulic fluid", "solvent", "caustic"],
    "lockout_tagout": ["lockout", "tagout", "loto", "energy isolation", "zero energy"],
    "hot_work": ["welding", "cutting torch", "grinding near flammable", "hot work permit"],
    "heavy_mechanical": ["press tonnage", "hydraulic press ram", "die change", "overhead crane"],
}

SAFETY_WARNING_TEMPLATE = """⚠️ **SAFETY CRITICAL — READ BEFORE PROCEEDING**

> **LOCKOUT/TAGOUT REQUIRED**: Before performing any maintenance on energized or pressurized equipment, follow LOTO procedures per **OSHA 29 CFR 1910.147 — Control of Hazardous Energy**. Verify de-energization with a calibrated meter before any contact.
>
> **Additional hazards identified**: {hazard_types}

---
"""


def detect_safety_hazards(text: str) -> dict:
    text_lower = text.lower()
    triggered = {}
    for hazard_type, keywords in SAFETY_KEYWORDS.items():
        matched = [kw for kw in keywords if kw in text_lower]
        if matched:
            triggered[hazard_type] = matched
    return triggered


def build_safety_warning(hazard_types: dict) -> str:
    hazard_display = ", ".join(h.replace("_", " ").upper() for h in hazard_types.keys())
    return SAFETY_WARNING_TEMPLATE.format(hazard_types=hazard_display)


async def check_safety(
    query: str,
    response_draft: str,
    equipment_context: dict,
    session_id: str,
    db: Optional[Session] = None,
) -> dict:
    combined_text = f"{query} {response_draft} {str(equipment_context)}"
    hazards = detect_safety_hazards(combined_text)
    safety_critical = len(hazards) > 0
    safety_prefix = ""
    safety_score = 1.0

    if safety_critical:
        safety_prefix = build_safety_warning(hazards)
        response_lower = response_draft.lower()
        has_loto = "lockout" in response_lower or "loto" in response_lower
        has_osha = "osha" in response_lower or "29 cfr" in response_lower
        has_warning = any(w in response_lower for w in ["warning", "caution", "danger"])

        if has_loto and has_osha:
            safety_score = 1.0
        elif has_loto or has_warning:
            safety_score = 0.7
        else:
            safety_score = 0.3

    if db and safety_critical:
        try:
            from models.orm_models import GuardrailLog
            log_entry = GuardrailLog(
                session_id=session_id,
                guardrail_type="safety",
                triggered=safety_critical,
                trigger_reason=json.dumps(list(hazards.keys())),
            )
            db.add(log_entry)
            db.commit()
        except Exception as e:
            logger.error(f"Failed to log guardrail trigger: {e}")

    return {
        "safety_critical": safety_critical,
        "safety_prefix": safety_prefix,
        "safety_score": safety_score,
        "triggered_conditions": list(hazards.keys()),
    }
