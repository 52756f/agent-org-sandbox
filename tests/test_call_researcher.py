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


def test_researcher_falls_back_to_gemini_when_huggingface_fails(monkeypatch):
    monkeypatch.setattr(config, "RESEARCHER_PROVIDER", "huggingface")
    monkeypatch.setattr(config, "RESEARCHER_FALLBACK_PROVIDER", "gemini")

    def _broken_huggingface(**kwargs):
        raise RuntimeError("Hugging Face rejected HF_TOKEN")

    monkeypatch.setattr(researcher_module, "call_huggingface", _broken_huggingface)
    monkeypatch.setattr(
        researcher_module,
        "call_gemini",
        lambda **kwargs: {"summary": "gemini-fallback", "findings": []},
    )

    result = researcher_module.call_researcher("x", [], "audit")

    assert result["summary"] == "gemini-fallback"


def test_researcher_raises_when_fallback_also_fails(monkeypatch):
    monkeypatch.setattr(config, "RESEARCHER_PROVIDER", "huggingface")
    monkeypatch.setattr(config, "RESEARCHER_FALLBACK_PROVIDER", "gemini")
    monkeypatch.setattr(
        researcher_module,
        "call_huggingface",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("hf down")),
    )
    monkeypatch.setattr(
        researcher_module,
        "call_gemini",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("gemini down too")),
    )

    try:
        researcher_module.call_researcher("x", [], "audit")
        assert False, "expected RuntimeError"
    except RuntimeError as e:
        assert "gemini down too" in str(e)


def test_researcher_no_fallback_configured_raises_primary_error(monkeypatch):
    monkeypatch.setattr(config, "RESEARCHER_PROVIDER", "huggingface")
    monkeypatch.setattr(config, "RESEARCHER_FALLBACK_PROVIDER", None)

    def _broken_huggingface(**kwargs):
        raise RuntimeError("Hugging Face rejected HF_TOKEN")

    monkeypatch.setattr(researcher_module, "call_huggingface", _broken_huggingface)

    try:
        researcher_module.call_researcher("x", [], "audit")
        assert False, "expected RuntimeError"
    except RuntimeError as e:
        assert "HF_TOKEN" in str(e)
