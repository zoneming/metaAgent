from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any
from urllib import error, request


TAVILY_SEARCH_URL = "https://api.tavily.com/search"


def default_tavily_transport(
    *,
    api_key: str,
    payload: dict[str, Any],
    timeout_sec: float = 8.0,
) -> dict[str, Any]:
    req = request.Request(
        TAVILY_SEARCH_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=timeout_sec) as response:
        raw = response.read().decode("utf-8")
    return json.loads(raw) if raw else {}


class TavilyWebSearchAdapter:
    def __init__(
        self,
        api_key: str | None,
        *,
        default_max_results: int = 4,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._default_max_results = max(1, min(default_max_results, 8))

    def search(
        self,
        *,
        query: str,
        max_results: int | None = None,
        transport: Callable[..., dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        normalized_query = query.strip()
        if not normalized_query:
            return self._safe_failure("invalid_request", "Web search needs a non-empty query.")
        if not self._api_key:
            return self._safe_failure("web_search_unavailable", "Web search is unavailable right now.")

        result_count = self._resolve_result_count(max_results)
        payload = {
            "query": normalized_query,
            "max_results": result_count,
            "search_depth": "basic",
            "include_raw_content": False,
            "include_answer": False,
        }
        call = transport or default_tavily_transport

        try:
            response = call(api_key=self._api_key, payload=payload)
        except (TimeoutError, error.URLError, ValueError, TypeError):
            return self._safe_failure("web_search_unavailable", "Web search is unavailable right now.")
        except Exception:
            return self._safe_failure("web_search_unavailable", "Web search is unavailable right now.")

        normalized_results = self._normalize_results(response.get("results"), result_count)
        return {
            "ok": True,
            "query": normalized_query,
            "results": normalized_results,
            "error": None,
        }

    def _resolve_result_count(self, max_results: int | None) -> int:
        if max_results is None:
            return self._default_max_results
        if max_results <= 0:
            return self._default_max_results
        return min(max_results, 8)

    @staticmethod
    def _normalize_results(raw_results: Any, max_results: int) -> list[dict[str, str]]:
        if not isinstance(raw_results, list):
            return []

        normalized: list[dict[str, str]] = []
        for entry in raw_results:
            if not isinstance(entry, dict):
                continue
            title = str(entry.get("title", "")).strip()
            url = str(entry.get("url", "")).strip()
            snippet = str(entry.get("content", "")).strip() or str(entry.get("snippet", "")).strip()
            if not title or not url:
                continue
            normalized.append(
                {
                    "title": title,
                    "url": url,
                    "snippet": snippet,
                    "source_type": "web",
                }
            )
            if len(normalized) >= max_results:
                break
        return normalized

    @staticmethod
    def _safe_failure(code: str, message: str) -> dict[str, Any]:
        return {
            "ok": False,
            "query": "",
            "results": [],
            "error": {
                "code": code,
                "message": message,
            },
        }
