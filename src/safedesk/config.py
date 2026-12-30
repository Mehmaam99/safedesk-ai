"""Settings loaded once from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).lower() == "true"


@dataclass(frozen=True)
class Settings:
    model: str = os.getenv("MODEL", "fake")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    max_model_calls: int = _int("MAX_MODEL_CALLS", 8)
    max_tool_calls: int = _int("MAX_TOOL_CALLS", 6)
    summarize_after: int = _int("SUMMARIZE_AFTER", 30)
    keep_messages: int = _int("KEEP_MESSAGES", 10)
    db_path: str = os.getenv("DB_PATH", "data/state.sqlite")
    propdesk_db_path: str = os.getenv("PROPDESK_DB_PATH", "data/propdesk.sqlite")
    propdesk_docs_dir: str = os.getenv("PROPDESK_DOCS_DIR", "data/propdesk_docs")
    mcp_servers: str = os.getenv("MCP_SERVERS", "propdesk_db,propdesk_docs")
    github_mcp_enabled: bool = _bool("GITHUB_MCP_ENABLED", False)
    github_token: str = os.getenv("GITHUB_TOKEN", "")
    guard_threshold: float = _float("GUARD_THRESHOLD", 0.5)
    guard_fail_open: bool = _bool("GUARD_FAIL_OPEN", False)
    prompt_guard_enabled: bool = _bool("PROMPT_GUARD_ENABLED", False)
    prompt_guard_model: str = os.getenv(
        "PROMPT_GUARD_MODEL", "meta-llama/llama-prompt-guard-2-86m"
    )
    dry_run: bool = _bool("DRY_RUN", True)
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = _int("SMTP_PORT", 587)
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    whatsapp_webhook_url: str = os.getenv("WHATSAPP_WEBHOOK_URL", "")
    decision_model: str = os.getenv("DECISION_MODEL", "")
    backup_model: str = os.getenv("BACKUP_MODEL", "")
    judge_model: str = os.getenv("JUDGE_MODEL", "")
    eval_trials: int = _int("EVAL_TRIALS", 3)
    langfuse_public_key: str = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    langfuse_secret_key: str = os.getenv("LANGFUSE_SECRET_KEY", "")
    langfuse_base_url: str = os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com")
    use_litellm: bool = _bool("USE_LITELLM", True)
    litellm_base_url: str = os.getenv("LITELLM_BASE_URL", "http://127.0.0.1:4000/v1")
    litellm_master_key: str = os.getenv("LITELLM_MASTER_KEY", "")
    litellm_api_key: str = (
        os.getenv("LITELLM_API_KEY") or os.getenv("LITELLM_MASTER_KEY", "")
    )
    litellm_langfuse_enabled: bool = _bool("LITELLM_LANGFUSE_ENABLED", False)
    mem0_enabled: bool = _bool("MEM0_ENABLED", False)
    mem0_llm_model: str = os.getenv("MEM0_LLM_MODEL", "openai/gpt-oss-20b")
    mem0_embed_model: str = os.getenv(
        "MEM0_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    mem0_embed_dims: int = _int("MEM0_EMBED_DIMS", 384)
    mem0_collection: str = os.getenv("MEM0_COLLECTION", "propdesk_memory")
    mem0_qdrant_path: str = os.getenv("MEM0_QDRANT_PATH", "data/qdrant")
    mem0_history_db_path: str = os.getenv("MEM0_HISTORY_DB_PATH", "data/mem0_history.db")
    mem0_recall_top_k: int = _int("MEM0_RECALL_TOP_K", 4)

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)


settings = Settings()