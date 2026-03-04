# Model routing configuration — single source of truth
MODEL_ROUTING = {
    "classify": "fast",
    "eval": "fast",
    "guardrail": "fast",
    "extract_alarm_code": "fast",
    "diagnose": "primary",
    "rca_generate": "primary",
    "synthesize": "primary",
    "report": "primary",
    "chat": "primary",
}


def get_model_for_task(task_type: str) -> str:
    """Returns the model name for a given task type."""
    import os
    tier = MODEL_ROUTING.get(task_type, "primary")
    if tier == "fast":
        return os.getenv("GROQ_MODEL_FAST", "llama-3.1-8b-instant")
    return os.getenv("GROQ_MODEL_PRIMARY", "llama-3.3-70b-versatile")
