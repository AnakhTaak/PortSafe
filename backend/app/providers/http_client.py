import json
import logging
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import truststore

logger = logging.getLogger(__name__)


class ProviderUnavailableError(RuntimeError):
    pass


class UrllibJsonHttpClient:
    def __init__(
        self,
        timeout_seconds: float = 8.0,
        retries: int = 1,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._retries = retries
        self._ssl_context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

    def get_json(self, url: str) -> object:
        request = Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "PortSafe-Demonstration/1.0",
            },
        )
        for attempt in range(self._retries + 1):
            try:
                with urlopen(
                    request,
                    timeout=self._timeout_seconds,
                    context=self._ssl_context,
                ) as response:
                    return json.loads(response.read())
            except HTTPError as error:
                if error.code != 429 and error.code < 500:
                    logger.warning(
                        "Official data provider returned HTTP %s",
                        error.code,
                    )
                    raise ProviderUnavailableError(
                        "The official data provider rejected the request."
                    ) from error
                if attempt == self._retries:
                    logger.warning(
                        "Official data provider remained unavailable after HTTP %s",
                        error.code,
                    )
                    raise ProviderUnavailableError(
                        "The official data provider is temporarily unavailable."
                    ) from error
            except (URLError, TimeoutError, json.JSONDecodeError) as error:
                if attempt == self._retries:
                    logger.warning(
                        "Official data provider request failed: %s",
                        type(error).__name__,
                    )
                    raise ProviderUnavailableError(
                        "The official data provider could not be reached."
                    ) from error
            time.sleep(0.2 * (attempt + 1))
        raise ProviderUnavailableError(
            "The official data provider could not be reached."
        )
