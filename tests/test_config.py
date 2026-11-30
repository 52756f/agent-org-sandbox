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
