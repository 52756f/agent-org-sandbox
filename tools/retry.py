import time
import urllib.error

import config

RETRYABLE_HTTP_STATUS = {429, 500, 502, 503, 504}


def is_retryable(exc: Exception) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in RETRYABLE_HTTP_STATUS
    if isinstance(exc, urllib.error.URLError):
        return True
    return False


def call_with_backoff(fn, max_attempts: int | None = None, base_delay: float | None = None, sleep=None):
    """Wraps a zero-arg callable (AGENT_ARCH.md Phase 4: "Exponential Backoff bei
    API-Fehlern"). Only transient transport errors (timeouts, 429/5xx) are retried;
    auth errors (401/403) and non-network exceptions fail immediately — retrying
    those would just burn attempts on an error that will never heal.

    `sleep`, `max_attempts` and `base_delay` are looked up dynamically (not as
    default-arg values bound at import time) so monkeypatching time.sleep or
    config in tests actually takes effect.
    """
    if sleep is None:
        sleep = time.sleep
    if max_attempts is None:
        max_attempts = config.API_RETRY_MAX_ATTEMPTS
    if base_delay is None:
        base_delay = config.API_RETRY_BASE_DELAY_SECONDS

    attempt = 0
    while True:
        attempt += 1
        try:
            return fn()
        except Exception as e:
            if not is_retryable(e) or attempt >= max_attempts:
                raise
            sleep(base_delay * (2 ** (attempt - 1)))
