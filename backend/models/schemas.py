"""
Pydantic v2 schemas for all AXIOM API inputs and outputs.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_role: str


class UserResponse(BaseModel):
    email: str
    role: str


# ---------------------------------------------------------------------------
# Equipment
# ---------------------------------------------------------------------------

class EquipmentResponse(BaseModel):
    id: int
    asset_tag: str
    name: str
    manufacturer: str
    model_number: str
    location: str
    install_date: str
    last_pm_date: str
    criticality: str
    status: str

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# AlarmCode
# ---------------------------------------------------------------------------

class AlarmCodeResponse(BaseModel):
    id: int
    asset_tag: str
    alarm_code: str
    severity: str
    short_description: str
    likely_causes: List[str]
    immediate_actions: List[str]
    requires_expert: bool
    related_alarm_codes: List[str]


# ---------------------------------------------------------------------------
# MaintenanceLog
# ---------------------------------------------------------------------------

class MaintenanceLogResponse(BaseModel):
    id: int
    asset_tag: str
    log_date: str
    technician_name: str
    technician_level: str
    fault_description: str
    alarm_codes_triggered: List[str]
    root_cause_identified: str
    resolution_steps: str
    parts_replaced: List[str]
    resolution_time_hours: float
    was_resolved: bool
    required_escalation: bool
    resolution_rating: Optional[int]


# ---------------------------------------------------------------------------
# Diagnose
# ---------------------------------------------------------------------------

class DiagnoseRequest(BaseModel):
    session_id: str
    query: str
    asset_tag: Optional[str] = None


class CitationItem(BaseModel):
    source_type: str          # manual | sop | resolution
    doc_id: str
    chunk_id: str
    title: str
    relevance_score: float
    verified: bool = False
    metadata: Dict[str, Any] = {}


class DiagnoseResponse(BaseModel):
    session_id: str
    diagnosis: str
    intent: str
    asset_tag: Optional[str]
    citations: List[CitationItem]
    prompt_version: str
    agent_path: List[str]
    safety_warning: Optional[str]
    eval_preview: Optional[Dict[str, float]]
    latency_ms: int


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

class FeedbackRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    was_helpful: bool
    comment: Optional[str] = None


# ---------------------------------------------------------------------------
# Knowledge search
# ---------------------------------------------------------------------------

class KnowledgeSearchRequest(BaseModel):
    q: str
    sources: Optional[str] = "manuals,sops,resolutions"
    asset_tag: Optional[str] = None


class KnowledgeChunk(BaseModel):
    source_type: str
    doc_id: str
    title: str
    content: str
    relevance_score: float
    metadata: Dict[str, Any] = {}


# ---------------------------------------------------------------------------
# Eval
# ---------------------------------------------------------------------------

class EvalSummaryResponse(BaseModel):
    avg_faithfulness: float
    avg_safety_score: float
    avg_completeness: float
    avg_latency_ms: float
    avg_user_rating: Optional[float]
    total_sessions: int
    period_days: int


class PromptPerformanceResponse(BaseModel):
    prompt_name: str
    version: str
    avg_faithfulness: float
    avg_rating: Optional[float]
    avg_latency_ms: float
    sample_count: int
    is_active: bool


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class RCAReportRequest(BaseModel):
    session_id: str


class ReportResponse(BaseModel):
    id: int
    session_id: str
    asset_tag: Optional[str]
    title: str
    content: str
    created_at: str
