"""
AXIOM — Industrial Knowledge Orchestration System
FastAPI application entry point.
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Load .env before any other imports that might need env vars
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle."""
    logger.info("AXIOM starting up...")

    # 1. Create database tables
    from models.database import engine
    from models.orm_models import Base
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized.")

    # 2. Validate prompt registry (fail fast if any prompts missing)
    try:
        from prompts.registry import list_prompts
        prompts = list_prompts()
        logger.info(f"Prompt registry loaded: {[p['name'] for p in prompts]}")
    except Exception as e:
        logger.critical(f"FATAL: Prompt registry failed to load: {e}")
        raise RuntimeError(f"Cannot start without valid prompt registry: {e}")

    # 3. Pre-warm ChromaDB client (lazy init on first request is fine, but log it)
    try:
        from rag.retriever import get_chroma_client, get_embedding_model
        client = get_chroma_client()
        model = get_embedding_model()
        collections = []
        for name in ["manuals", "sops", "resolutions"]:
            try:
                col = client.get_collection(name)
                collections.append(f"{name}:{col.count()}")
            except Exception:
                collections.append(f"{name}:NOT_FOUND")
        logger.info(f"ChromaDB collections: {', '.join(collections)}")
        logger.info("Embedding model loaded.")
    except Exception as e:
        logger.warning(f"ChromaDB/embedding pre-warm failed: {e}. Will retry on first request.")

    # 4. Initialize LangGraph (pre-compile)
    try:
        from agents.graph import get_graph
        graph = get_graph()
        logger.info("LangGraph agent graph compiled.")
    except Exception as e:
        logger.warning(f"LangGraph pre-compilation warning: {e}")

    logger.info("AXIOM startup complete. Ready to serve requests.")
    yield
    logger.info("AXIOM shutting down.")


app = FastAPI(
    title="AXIOM — Industrial Knowledge Orchestration System",
    description="Multi-source RAG + LangGraph agent for industrial fault diagnosis",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
from api.auth import router as auth_router
from api.diagnose import router as diagnose_router
from api.equipment import router as equipment_router
from api.evaluation import router as eval_router
from api.reports import router as reports_router

app.include_router(auth_router)
app.include_router(diagnose_router)
app.include_router(equipment_router)
app.include_router(eval_router)
app.include_router(reports_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "AXIOM", "version": "1.0.0"}


@app.get("/")
def root():
    return {
        "message": "AXIOM Industrial Knowledge Orchestration System",
        "docs": "/docs",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
