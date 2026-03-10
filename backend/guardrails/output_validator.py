"""Output validator for AXIOM agent structured outputs."""

import json
import logging
from typing import Any, Type
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

VALID_INTENTS = {
    "fault_diagnosis", "procedure_lookup", "alarm_lookup",
    "maintenance_history", "report_request", "general_question"
}


class IntentClassifierOutput(BaseModel):
    intent: str = "general_question"
    asset_tag: str | None = None
    alarm_codes: list[str] = []
    urgency: str = "normal"
    equipment_mentioned: str | None = None
    key_symptoms: list[str] = []
    confidence: float = 0.8


class SafetyCheckerOutput(BaseModel):
    safety_critical: bool = False
    triggered_conditions: list[str] = []
    required_warning: str | None = None
    safety_score: float = 1.0


class EvalJudgeOutput(BaseModel):
    faithfulness_score: float = 0.7
    groundedness_score: float = 0.7
    safety_score: float = 1.0
    answer_completeness: float = 0.7
    reasoning: str = ""


class QueryExpanderOutput(BaseModel):
    original: str
    alternatives: list[str]


def validate_and_parse(raw_output: str, schema_class: Type[BaseModel]) -> tuple[Any, bool]:
    text = raw_output.strip()
    json_start = text.find("{")
    json_end = text.rfind("}") + 1
    if json_start >= 0 and json_end > json_start:
        text = text[json_start:json_end]
    try:
        data = json.loads(text)
        parsed = schema_class(**data)
        if isinstance(parsed, IntentClassifierOutput):
            if parsed.intent not in VALID_INTENTS:
                parsed.intent = "general_question"
            if parsed.urgency not in ["critical", "normal"]:
                parsed.urgency = "normal"
        if isinstance(parsed, EvalJudgeOutput):
            parsed.faithfulness_score = max(0.0, min(1.0, parsed.faithfulness_score))
            parsed.groundedness_score = max(0.0, min(1.0, parsed.groundedness_score))
            parsed.safety_score = max(0.0, min(1.0, parsed.safety_score))
            parsed.answer_completeness = max(0.0, min(1.0, parsed.answer_completeness))
        return parsed, True
    except (json.JSONDecodeError, ValidationError, Exception) as e:
        logger.warning(f"Output validation failed for {schema_class.__name__}: {e}")
        return None, False


async def validated_llm_call(
    task_type: str,
    messages: list,
    schema_class: Type[BaseModel],
    fallback: Any = None,
) -> Any:
    from utils.groq_client import groq_call
    try:
        response = await groq_call(task_type=task_type, messages=messages, response_format={"type": "json_object"}, temperature=0.1, max_tokens=1000)
        raw = response.choices[0].message.content
        parsed, success = validate_and_parse(raw, schema_class)
        if success:
            return parsed
        correction = messages + [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": f"Return ONLY valid JSON. Required fields: {list(schema_class.model_fields.keys())}"},
        ]
        response2 = await groq_call(task_type=task_type, messages=correction, response_format={"type": "json_object"}, temperature=0.0, max_tokens=1000)
        parsed2, success2 = validate_and_parse(response2.choices[0].message.content, schema_class)
        return parsed2 if success2 else fallback
    except Exception as e:
        logger.error(f"validated_llm_call error: {e}")
        return fallback
