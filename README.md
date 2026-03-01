# AXIOM — Industrial Knowledge Orchestration System

> *When a junior technician faces a machine fault at 2am, AXIOM reasons across 400-page manuals, 5 years of maintenance logs, alarm codes, and SOPs — simultaneously — like a 20-year veteran would.*

---

## The Problem

Industrial technicians face a critical knowledge gap: equipment manuals are enormous, maintenance history is unstructured, alarm codes are cryptic, and experienced engineers aren't always available. A fault at 2am on a critical CNC machine can cost thousands per hour of downtime.

AXIOM ingests ALL available knowledge sources and, when a technician describes a fault or pastes an alarm code, it:

1. **Retrieves** relevant context from manuals, SOPs, and historical logs simultaneously
2. **Fuses** evidence across sources and reasons through root causes
3. **Generates** a structured Root Cause Analysis with step-by-step resolution
4. **Cites** every source it used (verifiable)
5. **Logs** the interaction for closed-loop evaluation and improvement

---

## Architecture

```
React Frontend (SSE streaming, real-time agent visibility)
    ↓
FastAPI (JWT auth, SSE endpoint, CORS)
    ↓
LangGraph Agent Graph (StateGraph — explicit, auditable):
  ┌─ Intent Classifier (8B) ─── extracts: intent, asset_tag, alarm_codes
  ├─ Equipment Resolver (SQLite) ── pure Python, no LLM
  ├─ Alarm Enricher (SQLite) ────── pure Python, no LLM
  ├─ Multi-Source Retriever ─────── ChromaDB × 3 + query expansion + reranking
  ├─ Safety Guardrail (8B) ──────── OSHA/LOTO detection, mandatory warnings
  ├─ Fault Diagnoser (70B) ──────── streaming, source-cited structured RCA
  └─ Response Assembler ─────────── citation verification + async eval trigger
    ↓
Groq API (llama-3.3-70b-versatile + llama-3.1-8b-instant)
    ↓
ChromaDB (manuals | sops | resolutions — 3 separate collections)
SQLite   (equipment | alarms | logs | eval_logs | prompt_performance | api_usage)
```

---

## Key Engineering Decisions

| Decision | Rationale |
|---|---|
| **LangGraph StateGraph** | Explicit state machine — every node is debuggable, testable, and auditable. No magic chains. |
| **Multi-source RAG fusion** | Single-source RAG misses critical cross-source context. A resolution log may contradict a manual section — AXIOM surfaces both. |
| **Query expansion before retrieval** | Industrial terminology is inconsistent ("servo fault" vs "axis drive error"). Expansion improves recall 30-40%. |
| **YAML prompt registry** | Prompts treated as versioned code artifacts. Roll back a prompt like a git revert. |
| **8B for classification + eval** | Saves 70B quota (6,000 req/day) for reasoning tasks that genuinely need scale. |
| **Async evaluation** | LLM-as-judge scoring runs after the response is sent — zero latency impact to the user path. |
| **Closed feedback loop** | Technician star ratings feed into `prompt_performance` table — data-driven prompt iteration. |
| **Citation verification** | Every citation checked against ChromaDB before displaying as verified in the UI. |

---

## Prompt Versioning

Prompts are YAML files with version tracking in `/backend/prompts/`. The **Eval Observatory** page shows per-version performance metrics:

```yaml
name: fault_diagnosis
version: "1.0.0"
model: primary
changelog:
  - version: "1.0.0"
    date: "2024-01-01"
    change: "Initial version"
```

The registry loads at FastAPI startup and fails fast if any prompt is missing. This is how production GenAI systems manage prompt lifecycle.

---

## SSE Streaming Events

The `/api/diagnose/stream` endpoint emits these real-time events:

| Event | Payload | When |
|---|---|---|
| `start` | `{session_id, intent, asset_tag_resolved}` | After intent classification |
| `agent_update` | `{node, status, message}` | Each agent node transition |
| `retrieval_complete` | `{chunks_found: {manuals, sops, resolutions}}` | After RAG |
| `token` | `{text}` | Each streamed LLM token |
| `citations` | `{citations: [...]}` | After response generated |
| `eval_preview` | `{safety_score, latency_ms}` | After safety check |
| `done` | `{session_id, prompt_version, total_latency_ms}` | Completion |

---

## Setup

### Prerequisites
- Python 3.11+
- Node.js 18+
- Free Groq API key: [console.groq.com](https://console.groq.com) → API Keys (60 seconds, no credit card)

### Backend

```bash
# 1. Clone and navigate
cd D:/Vscode/Axiom/backend

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env and add your GROQ_API_KEY

# 5. Generate synthetic data + embed into ChromaDB (~3-5 minutes)
python -m data.seed_data

# 6. Start backend
uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd D:/Vscode/Axiom/frontend
npm install
npm run dev
# Open http://localhost:5173
```

---

## Demo Users

| Email | Password | Role |
|---|---|---|
| `tech_l1@axiom.com` | `axiom2024` | Level 1 Technician |
| `tech_l2@axiom.com` | `axiom2024` | Level 2 Technician |
| `engineer@axiom.com` | `axiom2024` | Engineer (full eval access) |

---

## Demo Flow

1. **Login** as `tech_l1@axiom.com`
2. Go to **Diagnostic Console** (`/diagnose`)
3. Select `CNC-001` from the equipment dropdown
4. Type: *"Spindle stopped with alarm E-0423 — machine was mid-cut on aluminum, coolant was running"*
5. Watch the **Agent Activity tracker** advance in real-time
6. See **Knowledge Sources** panel populate with cited manuals, SOPs, and resolution logs
7. Read the **structured RCA** with numbered steps and source citations
8. Submit a **star rating** via the feedback widget
9. Visit **Eval Observatory** (`/eval`) to see the scored evaluation entry

---

## Knowledge Base (Synthetic Data)

| Source | Count | Content |
|---|---|---|
| Equipment records | 20 | CNC machines, conveyors, presses, pumps, PLCs |
| Alarm codes | ~150 | With causes, immediate actions, severity |
| Maintenance logs | ~800 | 3 years of fault history with resolutions |
| Manual chapters | 20 | Installation, Operation, Troubleshooting, Maintenance, Safety |
| SOPs | 15 | LOTO, bearing replacement, hydraulic fluid, PLC backup, etc. |
| Resolution embeddings | 200 | Best-rated logs formatted as retrieval knowledge |

---

## What This Demonstrates

- **Multi-source RAG** with query expansion and score-based reranking
- **LangGraph** agent orchestration with typed state and conditional routing
- **Production prompt management**: versioning, A/B eval, rollback capability
- **Closed-loop evaluation**: LLM-as-judge + human feedback → prompt performance metrics
- **Cost-aware model routing**: 8B for classification/eval, 70B for reasoning
- **Real-time SSE streaming** with agent-step visibility
- **Safety guardrails** for industrial domain (OSHA/LOTO detection)
- **Citation verification** against ChromaDB before display
- **Full observability**: every LLM call logged with model, tokens, latency

---

## API Reference

Full OpenAPI docs available at `http://localhost:8000/docs` when backend is running.

Key endpoints:

```
POST /api/auth/login           — JWT authentication
POST /api/diagnose/stream      — SSE streaming diagnosis
GET  /api/equipment            — Equipment catalog
GET  /api/equipment/{tag}      — Equipment detail + alarms + logs
GET  /api/knowledge/search     — Direct vector search
GET  /api/eval/summary         — 7-day rolling metrics
GET  /api/eval/prompt-performance — Per-version prompt metrics
POST /api/feedback/{session}   — Submit technician feedback
POST /api/reports/rca          — Generate RCA report
```

---

*Built with: FastAPI · LangGraph · Groq · ChromaDB · sentence-transformers · React · Recharts · Tailwind CSS*
