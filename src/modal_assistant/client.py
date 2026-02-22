"""Local: httpx client for Modal endpoint."""

from __future__ import annotations

import threading
from urllib.parse import unquote

import httpx


class ModalClient:
    """Talks to the Modal Assistant endpoint."""

    def __init__(self, generate_url: str, health_url: str) -> None:
        self._generate_url = generate_url.rstrip("/")
        self._health_url = health_url.rstrip("/")
        self._http = httpx.Client(timeout=300.0)

    def generate(
        self, text: str, history: list[dict]
    ) -> tuple[bytes, str]:
        """POST text + history, return (wav_bytes, response_text)."""
        resp = self._http.post(
            self._generate_url,
            json={"text": text, "history": history},
        )
        resp.raise_for_status()
        wav_bytes = resp.content
        response_text = unquote(resp.headers.get("x-response-text", ""))
        return wav_bytes, response_text

    def warm_up(self) -> None:
        """Fire-and-forget health ping to wake the container."""
        def _ping():
            try:
                self._http.get(self._health_url, timeout=300.0)
            except httpx.HTTPError:
                pass
        threading.Thread(target=_ping, daemon=True).start()

    def close(self) -> None:
        self._http.close()
