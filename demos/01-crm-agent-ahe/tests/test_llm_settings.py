import os

from crm_agent.llm import DEFAULT_BASE_URL, DEFAULT_MODEL, get_llm_settings


def test_get_llm_settings_prefers_siliconflow(monkeypatch):
    monkeypatch.setenv("SILICONFLOW_API_KEY", "sf-test-key")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("SILICONFLOW_BASE_URL", raising=False)
    monkeypatch.delenv("SILICONFLOW_MODEL", raising=False)
    settings = get_llm_settings()
    assert settings is not None
    assert settings.api_key == "sf-test-key"
    assert settings.base_url == DEFAULT_BASE_URL
    assert settings.model == DEFAULT_MODEL


def test_get_llm_settings_missing_key(monkeypatch):
    for key in (
        "SILICONFLOW_API_KEY",
        "OPENAI_API_KEY",
        "SILICONFLOW_BASE_URL",
        "OPENAI_BASE_URL",
        "SILICONFLOW_MODEL",
        "OPENAI_MODEL",
    ):
        monkeypatch.delenv(key, raising=False)
    assert get_llm_settings() is None
