"""SiliconFlow (OpenAI-compatible) client helpers for interactive LLM mode."""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_BASE_URL = "https://api.siliconflow.cn/v1"
DEFAULT_MODEL = "Pro/deepseek-ai/DeepSeek-R1"


@dataclass(frozen=True)
class LLMSettings:
    api_key: str
    base_url: str
    model: str


def load_dotenv_if_present() -> None:
    """Load demo/.env when python-dotenv is installed."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    from crm_agent.config import ROOT

    load_dotenv(ROOT / ".env", override=False)


def get_llm_settings() -> LLMSettings | None:
    """
    Prefer SiliconFlow env vars; fall back to OPENAI_* for compatibility.

    Required: SILICONFLOW_API_KEY or OPENAI_API_KEY
    """
    load_dotenv_if_present()
    api_key = (
        os.getenv("SILICONFLOW_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or ""
    ).strip()
    if not api_key:
        return None

    base_url = (
        os.getenv("SILICONFLOW_BASE_URL")
        or os.getenv("OPENAI_BASE_URL")
        or DEFAULT_BASE_URL
    ).rstrip("/")
    model = (
        os.getenv("SILICONFLOW_MODEL")
        or os.getenv("OPENAI_MODEL")
        or DEFAULT_MODEL
    )
    return LLMSettings(api_key=api_key, base_url=base_url, model=model)


def build_openai_client(settings: LLMSettings):
    from openai import OpenAI

    return OpenAI(api_key=settings.api_key, base_url=settings.base_url)


def build_chat_model(settings: LLMSettings, *, temperature: float = 0):
    """LangChain ChatOpenAI pointed at SiliconFlow."""
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.model,
        api_key=settings.api_key,
        base_url=settings.base_url,
        temperature=temperature,
    )
