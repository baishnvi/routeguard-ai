"""Small JSON-over-HTTP client shared by every external provider."""

from __future__ import annotations

import logging
import time
from typing import Any

import requests
from django.conf import settings

from common.errors import ProviderError, ProviderRateLimited, ProviderTimeout

logger = logging.getLogger(__name__)
RETRY_DELAY_SECONDS = 0.6


def get_json(
    service: str, url: str, params: dict[str, Any], *, attempts: int = 2
) -> tuple[int, Any]:
    """GET `url` and return (status, parsed body).

    Connection failures, timeouts and 5xx are retried once. 429 raises straight away. Other 4xx
    responses are returned, because providers explain them in the body. URLs are never logged:
    their query string can carry an access token.
    """
    failure: Exception = ProviderError(f"The {service} service is unavailable. Try again shortly.")
    for attempt in range(attempts):
        if attempt:
            time.sleep(RETRY_DELAY_SECONDS)
        try:
            response = requests.get(
                url,
                params=params,
                timeout=(6, settings.HTTP_TIMEOUT_SECONDS),
                headers={"User-Agent": settings.HTTP_USER_AGENT},
            )
        except requests.Timeout:
            logger.warning("%s: timeout (attempt %d)", service, attempt + 1)
            failure = ProviderTimeout(f"The {service} service took too long to respond. Try again.")
            continue
        except requests.RequestException as exc:
            logger.warning("%s: %s (attempt %d)", service, type(exc).__name__, attempt + 1)
            failure = ProviderError(f"Could not reach the {service} service. Try again shortly.")
            continue

        if response.status_code == 429:
            logger.warning("%s: rate limited", service)
            raise ProviderRateLimited(
                f"The {service} service is limiting requests right now. Wait a minute and retry."
            )
        if response.status_code >= 500:
            logger.warning("%s: HTTP %d", service, response.status_code)
            continue
        try:
            return response.status_code, response.json()
        except ValueError:
            logger.warning("%s: non-JSON body, HTTP %d", service, response.status_code)
    raise failure
