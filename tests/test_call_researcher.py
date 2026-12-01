import config
import tools.call_researcher as researcher_module


def test_researcher_routes_to_huggingface_by_default(monkeypatch):
    monkeypatch.setattr(config, "RESEARCHER_PROVIDER", "huggingface")
    monkeypatch.setattr(
        researcher_module,
        "call_huggingface",
        lambda **kwargs: {"summary": "hf", "findings": []},
    )

    result = researcher_module.call_researcher("x", [], "audit")

    assert result["summary"] == "hf"


def test_researcher_can_use_gemini_fallback(monkeypatch):
    monkeypatch.setattr(config, "RESEARCHER_PROVIDER", "gemini")
    monkeypatch.setattr(
        researcher_module,
        "call_gemini",
        lambda **kwargs: {"summary": "gemini", "findings": []},
    )

    result = researcher_module.call_researcher("x", [], "audit")

    assert result["summary"] == "gemini"
