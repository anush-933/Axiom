export interface Equipment {
  id: number
  asset_tag: string
  name: string
  manufacturer: string
  model_number: string
  location: string
  install_date: string
  last_pm_date: string
  criticality: 'critical' | 'high' | 'medium' | 'low'
  status: 'operational' | 'under_maintenance' | 'degraded' | 'offline'
}

export interface AlarmCode {
  id: number
  asset_tag: string
  alarm_code: string
  severity: 'critical' | 'warning' | 'info'
  short_description: string
  likely_causes: string[]
  immediate_actions: string[]
  requires_expert: boolean
  related_alarm_codes: string[]
}

export interface MaintenanceLog {
  id: number
  asset_tag: string
  log_date: string
  technician_name: string
  technician_level: string
  fault_description: string
  alarm_codes_triggered: string[]
  root_cause_identified: string
  resolution_steps: string
  parts_replaced: string[]
  resolution_time_hours: number
  was_resolved: boolean
  required_escalation: boolean
  resolution_rating: number | null
}

export interface Citation {
  source_type: 'manual' | 'sop' | 'resolution'
  doc_id: string
  chunk_id: string
  title: string
  relevance_score: number
  verified: boolean
  metadata: Record<string, unknown>
}

export interface SSEEvent {
  event: string
  data: Record<string, unknown>
}

export interface DiagnosisMessage {
  role: 'user' | 'axiom'
  content: string
  session_id: string
  agent_path?: string[]
  citations?: Citation[]
  safety_warning?: string
  prompt_version?: string
  eval_scores?: { faithfulness?: number; safety?: number; completeness?: number }
  latency_ms?: number
  is_streaming?: boolean
  timestamp: Date
}

export interface EvalSummary {
  avg_faithfulness: number
  avg_safety_score: number
  avg_completeness: number
  avg_latency_ms: number
  avg_user_rating: number | null
  total_sessions: number
  period_days: number
}

export interface PromptPerformance {
  prompt_name: string
  version: string
  avg_faithfulness: number
  avg_rating: number | null
  avg_latency_ms: number
  sample_count: number
  is_active: boolean
  updated_at: string | null
}
