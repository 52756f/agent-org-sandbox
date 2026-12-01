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


def test_researcher_defaults_to_huggingface_glm(monkeypatch):
    monkeypatch.setattr(config, "RESEARCHER_PROVIDER", "huggingface")
    monkeypatch.setattr(config, "HUGGINGFACE_MODEL", None)
    monkeypatch.setattr(
        config,
        "HUGGINGFACE_MODEL_BY_TASK",
        {
            "audit": "zai-org/GLM-5.3:featherless-ai",
            "new_project": "zai-org/GLM-5.3:featherless-ai",
        },
    )
    monkeypatch.setattr(
        config,
        "HUGGINGFACE_MODEL_FALLBACK",
        "zai-org/GLM-5.3:featherless-ai",
    )

    assert config.researcher_api_key_env() == "HF_TOKEN"
    assert config.researcher_provider_label() == "Hugging Face"
    assert config.researcher_model_for("audit") == "zai-org/GLM-5.3:featherless-ai"


def test_researcher_can_still_use_gemini_explicitly(monkeypatch):
    monkeypatch.setattr(config, "RESEARCHER_PROVIDER", "gemini")
    monkeypatch.setattr(config, "GOOGLE_MODEL", None)

    assert config.researcher_api_key_env() == "GOOGLE_API_KEY"
    assert config.researcher_model_for("audit").startswith("gemini-")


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
