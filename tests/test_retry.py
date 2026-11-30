import urllib.error

import pytest

from tools.retry import call_with_backoff


def test_succeeds_immediately_without_sleeping_when_no_error():
    sleeps = []
    result = call_with_backoff(lambda: 42, sleep=sleeps.append)
    assert result == 42
    assert sleeps == []


def test_retries_on_url_error_then_succeeds():
    calls = []
    sleeps = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.URLError("boom")
        return "ok"

    result = call_with_backoff(flaky, max_attempts=3, base_delay=1.0, sleep=sleeps.append)

    assert result == "ok"
    assert len(calls) == 3
    assert sleeps == [1.0, 2.0]  # exponential: base_delay * 2**(attempt-1)


def test_retries_on_retryable_http_status_then_succeeds():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 2:
            raise urllib.error.HTTPError("http://x", 503, "Service Unavailable", {}, None)
        return "ok"

    result = call_with_backoff(flaky, max_attempts=3, base_delay=0.1, sleep=lambda s: None)
    assert result == "ok"
    assert len(calls) == 2


def test_does_not_retry_on_non_retryable_http_status():
    calls = []
    sleeps = []

    def always_unauthorized():
        calls.append(1)
        raise urllib.error.HTTPError("http://x", 401, "Unauthorized", {}, None)

    with pytest.raises(urllib.error.HTTPError):
        call_with_backoff(always_unauthorized, max_attempts=3, sleep=sleeps.append)

    assert len(calls) == 1
    assert sleeps == []


def test_does_not_retry_non_network_exceptions():
    sleeps = []

    def raises_value_error():
        raise ValueError("not a transport error")

    with pytest.raises(ValueError):
        call_with_backoff(raises_value_error, max_attempts=3, sleep=sleeps.append)

    assert sleeps == []


def test_call_with_backoff_reads_max_attempts_from_config(monkeypatch):
    import tools.retry as retry_module

    monkeypatch.setattr(retry_module.config, "API_RETRY_MAX_ATTEMPTS", 2)
    calls = []

    def always_fails():
        calls.append(1)
        raise urllib.error.URLError("persistent")

    with pytest.raises(urllib.error.URLError):
        call_with_backoff(always_fails, sleep=lambda s: None)

    assert len(calls) == 2


def test_gives_up_after_max_attempts():
    calls = []
    sleeps = []

    def always_fails():
        calls.append(1)
        raise urllib.error.URLError("persistent")

    with pytest.raises(urllib.error.URLError):
        call_with_backoff(always_fails, max_attempts=3, base_delay=1.0, sleep=sleeps.append)

    assert len(calls) == 3
    assert sleeps == [1.0, 2.0]
