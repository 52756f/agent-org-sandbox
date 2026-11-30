import time
import urllib.error

RETRYABLE_HTTP_STATUS = {429, 500, 502, 503, 504}


def is_retryable(exc: Exception) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in RETRYABLE_HTTP_STATUS
    if isinstance(exc, urllib.error.URLError):
        return True
    return False


def call_with_backoff(fn, max_attempts: int = 3, base_delay: float = 1.0, sleep=None):
    """Wraps a zero-arg callable (AGENT_ARCH.md Phase 4: "Exponential Backoff bei
    API-Fehlern"). Only transient transport errors (timeouts, 429/5xx) are retried;
    auth errors (401/403) and non-network exceptions fail immediately — retrying
    those would just burn attempts on an error that will never heal.

    `sleep` is looked up dynamically (not as a default-arg value bound at import
    time) so monkeypatching time.sleep in tests actually takes effect.
    """
    if sleep is None:
        sleep = time.sleep

    attempt = 0
    while True:
        attempt += 1
        try:
            return fn()
        except Exception as e:
            if not is_retryable(e) or attempt >= max_attempts:
                raise
            sleep(base_delay * (2 ** (attempt - 1)))
