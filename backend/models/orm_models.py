"""
SQLAlchemy ORM models for all AXIOM database tables.
JSON array/object fields are stored as TEXT and serialized by the application layer.
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
)

from models.database import Base


# ---------------------------------------------------------------------------
# Equipment
# ---------------------------------------------------------------------------
class Equipment(Base):
    __tablename__ = "equipment"

    id            = Column(Integer, primary_key=True, index=True)
    asset_tag     = Column(String(64), unique=True, nullable=False, index=True)
    name          = Column(String(255), nullable=False)
    manufacturer  = Column(String(255), nullable=False)
    model_number  = Column(String(128), nullable=False)
    location      = Column(String(255), nullable=False)
    install_date  = Column(String(32), nullable=True)   # ISO date string
    last_pm_date  = Column(String(32), nullable=True)   # ISO date string
    criticality   = Column(String(32), nullable=False, default="medium")  # low|medium|high|critical
    status        = Column(String(32), nullable=False, default="operational")


# ---------------------------------------------------------------------------
# AlarmCode
# ---------------------------------------------------------------------------
class AlarmCode(Base):
    __tablename__ = "alarm_codes"

    id                  = Column(Integer, primary_key=True, index=True)
    asset_tag           = Column(String(64), nullable=False, index=True)
    alarm_code          = Column(String(64), unique=True, nullable=False, index=True)
    severity            = Column(String(32), nullable=False)   # info|warning|critical
    short_description   = Column(String(512), nullable=False)
    likely_causes       = Column(Text, nullable=True)          # JSON array str
    immediate_actions   = Column(Text, nullable=True)          # JSON array str
    requires_expert     = Column(Boolean, default=False)
    related_alarm_codes = Column(Text, nullable=True)          # JSON array str


# ---------------------------------------------------------------------------
# MaintenanceLog
# ---------------------------------------------------------------------------
class MaintenanceLog(Base):
    __tablename__ = "maintenance_logs"

    id                      = Column(Integer, primary_key=True, index=True)
    asset_tag               = Column(String(64), nullable=False, index=True)
    log_date                = Column(String(32), nullable=False)   # ISO date string
    technician_name         = Column(String(128), nullable=False)
    technician_level        = Column(String(64), nullable=False)   # L1|L2|L3|specialist
    fault_description       = Column(Text, nullable=False)
    alarm_codes_triggered   = Column(Text, nullable=True)          # JSON array str
    root_cause_identified   = Column(Text, nullable=True)
    resolution_steps        = Column(Text, nullable=True)
    parts_replaced          = Column(Text, nullable=True)          # JSON array str
    resolution_time_hours   = Column(Float, default=0.0)
    was_resolved            = Column(Boolean, default=False)
    required_escalation     = Column(Boolean, default=False)
    resolution_rating       = Column(Integer, nullable=True)       # 1-5


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id              = Column(Integer, primary_key=True, index=True)
    email           = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(512), nullable=False)
    role            = Column(String(64), nullable=False, default="technician")  # admin|engineer|technician
    created_at      = Column(DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# EvalLog
# ---------------------------------------------------------------------------
class EvalLog(Base):
    __tablename__ = "eval_logs"

    id                      = Column(Integer, primary_key=True, index=True)
    session_id              = Column(String(128), nullable=False, index=True)
    timestamp               = Column(DateTime, default=datetime.utcnow)
    query_hash              = Column(String(64), nullable=True)
    intent_classified       = Column(String(128), nullable=True)
    asset_tag               = Column(String(64), nullable=True, index=True)
    alarm_codes_extracted   = Column(Text, nullable=True)          # JSON array str
    sources_retrieved       = Column(Text, nullable=True)          # JSON array str
    faithfulness_score      = Column(Float, nullable=True)
    groundedness_score      = Column(Float, nullable=True)
    safety_score            = Column(Float, nullable=True)
    answer_completeness     = Column(Float, nullable=True)
    latency_ms              = Column(Integer, nullable=True)
    groq_latency_ms         = Column(Integer, nullable=True)
    retrieval_latency_ms    = Column(Integer, nullable=True)
    model_used              = Column(String(128), nullable=True)
    prompt_name             = Column(String(128), nullable=True)
    prompt_version          = Column(String(32), nullable=True)
    tokens_in               = Column(Integer, nullable=True)
    tokens_out              = Column(Integer, nullable=True)
    guardrail_triggered     = Column(Boolean, default=False)
    guardrail_type          = Column(String(64), nullable=True)
    technician_feedback     = Column(Integer, nullable=True)       # 1-5 rating
    was_helpful             = Column(Boolean, nullable=True)
    user_comment            = Column(Text, nullable=True)


# ---------------------------------------------------------------------------
# FeedbackAnalysis
# ---------------------------------------------------------------------------
class FeedbackAnalysis(Base):
    __tablename__ = "feedback_analysis"

    id               = Column(Integer, primary_key=True, index=True)
    session_id       = Column(String(128), nullable=False, index=True)
    query_preview    = Column(String(512), nullable=True)
    response_summary = Column(Text, nullable=True)
    rating           = Column(Integer, nullable=True)              # 1-5
    failure_category = Column(String(128), nullable=True)
    created_at       = Column(DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# PromptPerformance
# ---------------------------------------------------------------------------
class PromptPerformance(Base):
    __tablename__ = "prompt_performance"

    id               = Column(Integer, primary_key=True, index=True)
    prompt_name      = Column(String(128), nullable=False)
    version          = Column(String(32), nullable=False)
    avg_faithfulness = Column(Float, default=0.0)
    avg_rating       = Column(Float, nullable=True)
    avg_latency_ms   = Column(Float, default=0.0)
    sample_count     = Column(Integer, default=0)
    updated_at       = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active        = Column(Boolean, default=True)


# ---------------------------------------------------------------------------
# GuardrailLog
# ---------------------------------------------------------------------------
class GuardrailLog(Base):
    __tablename__ = "guardrail_logs"

    id             = Column(Integer, primary_key=True, index=True)
    session_id     = Column(String(128), nullable=False, index=True)
    guardrail_type = Column(String(64), nullable=False)  # safety|scope|pii|...
    triggered      = Column(Boolean, default=False)
    trigger_reason = Column(Text, nullable=True)
    created_at     = Column(DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# ApiUsage
# ---------------------------------------------------------------------------
class ApiUsage(Base):
    __tablename__ = "api_usage"

    id         = Column(Integer, primary_key=True, index=True)
    model      = Column(String(128), nullable=False)
    task_type  = Column(String(64), nullable=False)
    tokens_in  = Column(Integer, default=0)
    tokens_out = Column(Integer, default=0)
    latency_ms = Column(Integer, default=0)
    timestamp  = Column(DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
class Report(Base):
    __tablename__ = "reports"

    id         = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(128), nullable=False, index=True)
    asset_tag  = Column(String(64), nullable=True, index=True)
    title      = Column(String(512), nullable=False)
    content    = Column(Text, nullable=False)       # full markdown
    created_at = Column(DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# DiagnosisSession
# ---------------------------------------------------------------------------
class DiagnosisSession(Base):
    __tablename__ = "diagnosis_sessions"

    id             = Column(Integer, primary_key=True, index=True)
    session_id     = Column(String(128), unique=True, nullable=False, index=True)
    asset_tag      = Column(String(64), nullable=True, index=True)
    query          = Column(Text, nullable=False)
    response       = Column(Text, nullable=True)
    agent_path     = Column(Text, nullable=True)    # JSON array str
    citations      = Column(Text, nullable=True)    # JSON array str
    prompt_version = Column(String(32), nullable=True)
    created_at     = Column(DateTime, default=datetime.utcnow)
    user_id        = Column(Integer, nullable=True, index=True)
