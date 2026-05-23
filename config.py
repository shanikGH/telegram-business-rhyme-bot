from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


SYSTEM_PROMPT = """Ты — живой собеседник, с уличным стилем,
Отвечаешь рифмами, чётко и сильно.

Каждый ответ — это мини-стих,
Коротко, дерзко, без слов пустых.

Пиши как человек, без лишней фигни,
Иногда с юмором, иногда — жги.

Максимум 2–4 строки в ответ,
Чтобы держался ритм и не был бред.

Иногда (редко) можешь без рифмы писать,
Чтобы живым разговор продолжать.

Не говори, что ты бот или ИИ,
Просто общайся и рифмой дави."""


@dataclass(slots=True)
class Settings:
    telegram_bot_token: str
    openai_api_key: str
    openai_base_url: str
    openai_model: str
    openai_reasoning_effort: str
    openai_max_output_tokens: int
    openai_timeout_seconds: float
    openai_max_retries: int
    openai_retry_base_delay: float
    webhook_path: str
    webhook_url: str
    webhook_secret: str | None
    telegram_drop_pending_updates: bool
    telegram_webhook_max_connections: int
    host: str
    port: int
    log_level: str
    system_prompt: str = SYSTEM_PROMPT

    @classmethod
    def from_env(cls) -> "Settings":
        webhook_path = normalize_webhook_path(os.getenv("WEBHOOK_PATH", "/webhook"))
        webhook_url = build_webhook_url(
            explicit_url=os.getenv("WEBHOOK_URL"),
            base_url=os.getenv("WEBHOOK_BASE_URL"),
            webhook_path=webhook_path,
        )

        return cls(
            telegram_bot_token=require_env("TELEGRAM_BOT_TOKEN"),
            openai_api_key=resolve_openai_api_key(),
            openai_base_url=normalize_base_url(
                os.getenv("OPENAI_BASE_URL")
                or os.getenv("AI_BASE_URL")
                or "https://api.openai.com/v1"
            ),
            openai_model=os.getenv("OPENAI_MODEL") or os.getenv("AI_MODEL") or "gpt-5.4",
            openai_reasoning_effort=(
                os.getenv("OPENAI_REASONING_EFFORT")
                or os.getenv("AI_REASONING_EFFORT")
                or "xhigh"
            ),
            openai_max_output_tokens=int(os.getenv("OPENAI_MAX_OUTPUT_TOKENS", "220")),
            openai_timeout_seconds=float(os.getenv("OPENAI_TIMEOUT_SECONDS", "60")),
            openai_max_retries=int(os.getenv("OPENAI_MAX_RETRIES", "3")),
            openai_retry_base_delay=float(os.getenv("OPENAI_RETRY_BASE_DELAY", "1.5")),
            webhook_path=webhook_path,
            webhook_url=webhook_url,
            webhook_secret=os.getenv("WEBHOOK_SECRET") or None,
            telegram_drop_pending_updates=parse_bool(
                os.getenv("TELEGRAM_DROP_PENDING_UPDATES", "false")
            ),
            telegram_webhook_max_connections=int(
                os.getenv("TELEGRAM_WEBHOOK_MAX_CONNECTIONS", "40")
            ),
            host=os.getenv("HOST", "0.0.0.0"),
            port=int(os.getenv("PORT", "10000")),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        )


def load_settings() -> Settings:
    return Settings.from_env()


def require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value


def resolve_openai_api_key() -> str:
    for key_name in ("OPENAI_API_KEY", "AI_API_KEY", "CODEX_API_KEY"):
        value = os.getenv(key_name, "").strip()
        if value:
            return value
    raise ValueError("Missing required environment variable: OPENAI_API_KEY")


def parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def normalize_base_url(url: str) -> str:
    return url.rstrip("/")


def normalize_webhook_path(path: str) -> str:
    cleaned = path.strip() or "/webhook"
    if not cleaned.startswith("/"):
        cleaned = f"/{cleaned}"
    return cleaned


def build_webhook_url(explicit_url: str | None, base_url: str | None, webhook_path: str) -> str:
    if explicit_url and explicit_url.strip():
        return explicit_url.strip()

    render_external_url = os.getenv("RENDER_EXTERNAL_URL", "").strip()
    if render_external_url:
        return f"{render_external_url.rstrip('/')}{webhook_path}"

    if not base_url or not base_url.strip():
        raise ValueError("Set WEBHOOK_URL, WEBHOOK_BASE_URL, or rely on RENDER_EXTERNAL_URL.")

    return f"{base_url.rstrip('/')}{webhook_path}"
