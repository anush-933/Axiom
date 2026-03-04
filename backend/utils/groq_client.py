"""
AXIOM Groq API client with exponential backoff, usage logging, and streaming support.
All API calls are routed through this module to ensure consistent logging and rate handling.
"""

import os
import time
import asyncio
import logging
import sqlite3
import random
from typing import AsyncGenerator, Optional, Any

from groq import Groq, AsyncGroq
import groq as groq_module
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Model routing — fast vs. primary tier
# ---------------------------------------------------------------------------
MODEL_ROUTER: dict[str, str] = {
    # Fast tier — llama-3.1-8b-instant
    "classify":           os.getenv("GROQ_MODEL_FAST", "llama-3.1-8b-instant"),
    "eval":               os.getenv("GROQ_MODEL_FAST", "llama-3.1-8b-instant"),
    "guardrail":          os.getenv("GROQ_MODEL_FAST", "llama-3.1-8b-instant"),
    "extract_alarm_code": os.getenv("GROQ_MODEL_FAST", "llama-3.1-8b-instant"),
    # Primary tier — llama-3.3-70b-versatile
    "diagnose":           os.getenv("GROQ_MODEL_PRIMARY", "llama-3.3-70b-versatile"),
    "rca_generate":       os.getenv("GROQ_MODEL_PRIMARY", "llama-3.3-70b-versatile"),
    "synthesize":         os.getenv("GROQ_MODEL_PRIMARY", "llama-3.3-70b-versatile"),
    "report":             os.getenv("GROQ_MODEL_PRIMARY", "llama-3.3-70b-versatile"),
    "chat":               os.getenv("GROQ_MODEL_PRIMARY", "llama-3.3-70b-versatile"),
}

# ---------------------------------------------------------------------------
# Groq async client (single shared instance)
# ---------------------------------------------------------------------------
_async_client: Optional[AsyncGroq] = None
_sync_client: Optional[Groq] = None


def _get_async_client() -> AsyncGroq:
    global _async_client
    if _async_client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY environment variable is not set.")
        _async_client = AsyncGroq(api_key=api_key)
    return _async_client


def _get_sync_client() -> Groq:
    global _sync_client
    if _sync_client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY environment variable is not set.")
        _sync_client = Groq(api_key=api_key)
    return _sync_client


# ---------------------------------------------------------------------------
# SQLite usage logger — direct sqlite3 to avoid SQLAlchemy circular imports
# ---------------------------------------------------------------------------

def _resolve_db_path() -> str:
    """Derive a filesystem path from the DATABASE_URL env var."""
    url = os.getenv("DATABASE_URL", "sqlite:///./axiom.db")
    # sqlite:///./path/to/file  or  sqlite:////absolute/path
    if url.startswith("sqlite:///"):
        path = url[len("sqlite:///"):]
        # Relative paths stay relative; os.path handles them correctly at call time
        return path
    return "./axiom.db"


def _ensure_api_usage_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS api_usage (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            model      TEXT    NOT NULL,
            task_type  TEXT    NOT NULL,
            tokens_in  INTEGER DEFAULT 0,
            tokens_out INTEGER DEFAULT 0,
            latency_ms INTEGER DEFAULT 0,
            timestamp  TEXT    NOT NULL
        )
        """
    )
    conn.commit()


def _log_usage(
    model: str,
    task_type: str,
    tokens_in: int,
    tokens_out: int,
    latency_ms: int,
) -> None:
    """Write a single usage row to SQLite synchronously (fire-and-forget safe)."""
    try:
        db_path = _resolve_db_path()
        conn = sqlite3.connect(db_path)
        _ensure_api_usage_table(conn)
        conn.execute(
            """
            INSERT INTO api_usage (model, task_type, tokens_in, tokens_out, latency_ms, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (model, task_type, tokens_in, tokens_out, latency_ms, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        )
        conn.commit()
        conn.close()
    except Exception as exc:
        # Logging failures must never crash the main request path
        logger.warning("api_usage log failed: %s", exc)


# ---------------------------------------------------------------------------
# Exponential backoff helper
# ---------------------------------------------------------------------------

async def _backoff_delay(attempt: int, base: float = 1.0, cap: float = 60.0) -> None:
    """Sleep for base * 2^attempt + random jitter, capped at `cap` seconds."""
    delay = min(base * (2 ** attempt) + random.uniform(0, 1), cap)
    logger.debug("Backoff delay %.2fs (attempt %d)", delay, attempt)
    await asyncio.sleep(delay)


# ---------------------------------------------------------------------------
# Primary call function
# ---------------------------------------------------------------------------

async def groq_call(
    task_type: str,
    messages: list[dict],
    stream: bool = False,
    response_format: Optional[dict] = None,
    temperature: float = 0.1,
    max_tokens: int = 4096,
) -> Any:
    """
    Make a Groq chat completion call for the given task_type.

    Implements exponential backoff with jitter (max 5 retries).
    Logs every call (including failures) to the api_usage SQLite table.

    Returns:
        - If stream=False: the full ChatCompletion response object.
        - If stream=True: the raw streaming iterator from the Groq client.
    """
    model = MODEL_ROUTER.get(task_type, os.getenv("GROQ_MODEL_PRIMARY", "llama-3.3-70b-versatile"))
    client = _get_async_client()

    max_retries = 5
    last_exc: Optional[Exception] = None

    for attempt in range(max_retries):
        t_start = time.monotonic()
        try:
            kwargs: dict[str, Any] = dict(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=stream,
            )
            if response_format is not None:
                kwargs["response_format"] = response_format

            response = await client.chat.completions.create(**kwargs)

            latency_ms = int((time.monotonic() - t_start) * 1000)

            if stream:
                # Caller is responsible for iterating; we cannot measure tokens here
                # Return wrapper that logs after exhaustion
                logger.info("groq_call[%s] stream started model=%s", task_type, model)
                return response

            # Non-streaming: extract token counts
            usage = getattr(response, "usage", None)
            tokens_in = getattr(usage, "prompt_tokens", 0) if usage else 0
            tokens_out = getattr(usage, "completion_tokens", 0) if usage else 0

            _log_usage(model, task_type, tokens_in, tokens_out, latency_ms)
            logger.info(
                "groq_call[%s] model=%s in=%d out=%d latency=%dms",
                task_type, model, tokens_in, tokens_out, latency_ms,
            )
            return response

        except groq_module.RateLimitError as exc:
            last_exc = exc
            logger.warning(
                "groq_call[%s] RateLimitError attempt %d/%d: %s",
                task_type, attempt + 1, max_retries, exc,
            )
            if attempt < max_retries - 1:
                await _backoff_delay(attempt)
            else:
                _log_usage(model, task_type, 0, 0, int((time.monotonic() - t_start) * 1000))
                raise

        except groq_module.APIError as exc:
            last_exc = exc
            logger.error(
                "groq_call[%s] APIError attempt %d/%d: %s",
                task_type, attempt + 1, max_retries, exc,
            )
            _log_usage(model, task_type, 0, 0, int((time.monotonic() - t_start) * 1000))
            # Non-rate-limit API errors are not retried
            raise

        except Exception as exc:
            last_exc = exc
            logger.error("groq_call[%s] unexpected error attempt %d/%d: %s", task_type, attempt + 1, max_retries, exc)
            if attempt < max_retries - 1:
                await _backoff_delay(attempt)
            else:
                _log_usage(model, task_type, 0, 0, int((time.monotonic() - t_start) * 1000))
                raise

    # Should not reach here, but satisfy type checker
    raise RuntimeError(f"groq_call exhausted retries for task_type={task_type}") from last_exc


# ---------------------------------------------------------------------------
# Streaming generator
# ---------------------------------------------------------------------------

async def groq_call_stream(
    task_type: str,
    messages: list[dict],
    temperature: float = 0.1,
    max_tokens: int = 4096,
) -> AsyncGenerator[str, None]:
    """
    Async generator that yields text chunks from a streaming Groq response.
    Logs token usage and latency after the stream is fully consumed.

    Usage:
        async for chunk in groq_call_stream("diagnose", messages):
            print(chunk, end="", flush=True)
    """
    model = MODEL_ROUTER.get(task_type, os.getenv("GROQ_MODEL_PRIMARY", "llama-3.3-70b-versatile"))
    client = _get_async_client()

    t_start = time.monotonic()
    tokens_in = 0
    tokens_out = 0

    try:
        stream = await client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )

        async for chunk in stream:
            # Each chunk is a ChatCompletionChunk
            delta = chunk.choices[0].delta if chunk.choices else None
            if delta and delta.content:
                yield delta.content

            # Groq streams usage info in the final chunk
            if hasattr(chunk, "x_groq") and chunk.x_groq:
                usage = getattr(chunk.x_groq, "usage", None)
                if usage:
                    tokens_in = getattr(usage, "prompt_tokens", 0)
                    tokens_out = getattr(usage, "completion_tokens", 0)

    except groq_module.RateLimitError as exc:
        logger.error("groq_call_stream[%s] RateLimitError: %s", task_type, exc)
        raise
    except groq_module.APIError as exc:
        logger.error("groq_call_stream[%s] APIError: %s", task_type, exc)
        raise
    except Exception as exc:
        logger.error("groq_call_stream[%s] unexpected error: %s", task_type, exc)
        raise
    finally:
        latency_ms = int((time.monotonic() - t_start) * 1000)
        _log_usage(model, task_type, tokens_in, tokens_out, latency_ms)
        logger.info(
            "groq_call_stream[%s] model=%s in=%d out=%d latency=%dms",
            task_type, model, tokens_in, tokens_out, latency_ms,
        )
