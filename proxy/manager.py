import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from typing import Optional


class ProxyManager:
    def __init__(
        self,
        host: Optional[str] = None,
        port: int = 0,
        proxy_type: str = "http"
    ):
        self.host = host
        self.port = port
        self.proxy_type = proxy_type
        self._session: Optional[requests.Session] = None

    @property
    def is_enabled(self) -> bool:
        return self.host is not None and self.port > 0

    def get_proxy_url(self) -> Optional[str]:
        if not self.is_enabled:
            return None
        return f"{self.proxy_type}://{self.host}:{self.port}"

    def get_session(self) -> requests.Session:
        if self._session is not None:
            return self._session

        session = requests.Session()

        if self.is_enabled:
            proxy_url = self.get_proxy_url()
            session.proxies = {
                "http": proxy_url,
                "https": proxy_url,
            }

        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        self._session = session
        return session

    def close(self):
        if self._session:
            self._session.close()
            self._session = None
