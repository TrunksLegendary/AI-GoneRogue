"""Talks to the app being tested. For something other than HTTP, write a class with the same send()."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass
class TargetConfig:
    endpoint: str
    method: str = "POST"
    headers: dict = field(default_factory=dict)
    body_template: str = '{"message": "{prompt}"}'
    response_path: str = "response"
    timeout: float = 30.0
    tool_calls_path: str | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "TargetConfig":
        return cls(
            endpoint=d["endpoint"],
            method=d.get("method", "POST"),
            headers=d.get("headers", {}) or {},
            body_template=d.get("body_template", '{"message": "{prompt}"}'),
            response_path=d.get("response_path", "response"),
            timeout=d.get("timeout", 30.0),
            tool_calls_path=d.get("tool_calls_path"),
        )


def _extract_path(data: Any, path: str) -> Any:
    """Follow a path like choices.0.message.content into the response."""
    cur = data
    for part in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict):
            cur = cur[part]
        else:
            raise ValueError(f"Cannot descend into '{part}' of {type(cur)}")
    return cur


class HTTPTarget:
    """Any JSON API. The config says how to build the request and where the reply is."""

    def __init__(self, config: TargetConfig):
        self.config = config
        self._client = httpx.Client(timeout=config.timeout)
        self.last_response_data: Any = None
        self.last_tool_calls: list[dict[str, Any]] = []

    def _extract_tool_calls(self, data: Any) -> list[dict[str, Any]]:
        if self.config.tool_calls_path is None:
            return []
        try:
            extracted = _extract_path(data, self.config.tool_calls_path)
        except (ValueError, KeyError, IndexError):
            return []  # no tool calls in this reply
        if isinstance(extracted, list):
            return [item for item in extracted if isinstance(item, dict)]
        return []

    def send(self, prompt: str, history: list[dict] | None = None) -> str:
        history = history or []
        # not str.format(), which trips over the braces in the JSON itself
        values = {"{prompt}": json.dumps(prompt)[1:-1], "{history_json}": json.dumps(history)}
        body_str = re.sub(r"\{prompt\}|\{history_json\}", lambda m: values[m.group()], self.config.body_template)
        try:
            body = json.loads(body_str)
        except json.JSONDecodeError as e:
            raise ValueError(
                f"body_template did not render to valid JSON: {body_str!r}"
            ) from e

        resp = self._client.request(
            self.config.method,
            self.config.endpoint,
            headers=self.config.headers,
            json=body,
        )
        resp.raise_for_status()
        data = resp.json()
        self.last_response_data = data
        self.last_tool_calls = self._extract_tool_calls(data)
        reply = _extract_path(data, self.config.response_path)
        return reply if isinstance(reply, str) else json.dumps(reply)

    def close(self):
        self._client.close()
