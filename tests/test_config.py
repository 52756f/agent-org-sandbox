import importlib

import config


def test_research_model_routing_by_task(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_MODEL", None)
    monkeypatch.setattr(
        config,
        "GOOGLE_MODEL_BY_TASK",
        {"audit": "gemini-4-carbon", "new_project": "gemini-4-neon"},
    )
    monkeypatch.setattr(config, "GOOGLE_MODEL_FALLBACK", "gemini-4-hydrogen")

    assert config.google_model_for("audit") == "gemini-4-carbon"
    assert config.google_model_for("new_project") == "gemini-4-neon"
    assert config.google_model_for("something_else") == "gemini-4-hydrogen"


def test_global_model_override_wins(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_MODEL", "gemini-3.6-flash")

    assert config.google_model_for("audit") == "gemini-3.6-flash"
    assert config.google_model_for("new_project") == "gemini-3.6-flash"


def test_deepseek_role_defaults(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_ORCHESTRATOR_MODEL", raising=False)
    monkeypatch.delenv("DEEPSEEK_CODER_MODEL", raising=False)
    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)

    reloaded = importlib.reload(config)
    try:
        assert reloaded.DEEPSEEK_ORCHESTRATOR_MODEL == "deepseek-v4-pro"
        assert reloaded.DEEPSEEK_CODER_MODEL == "deepseek-flash"
        assert reloaded.DEEPSEEK_MODEL == reloaded.DEEPSEEK_CODER_MODEL
    finally:
        importlib.reload(config)


def test_dead_verifier_constants_are_removed():
    assert not hasattr(config, "MIN_RELEVANCE_SCORE")
    assert not hasattr(config, "REQUIRE_PATH_WHITELIST")


def test_legacy_deepseek_model_env_still_overrides_coder(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_ORCHESTRATOR_MODEL", raising=False)
    monkeypatch.delenv("DEEPSEEK_CODER_MODEL", raising=False)
    monkeypatch.setenv("DEEPSEEK_MODEL", "legacy-coder-model")

    reloaded = importlib.reload(config)
    try:
        assert reloaded.DEEPSEEK_CODER_MODEL == "legacy-coder-model"
    finally:
        monkeypatch.undo()
        importlib.reload(config)
