from __future__ import annotations

import json
import ssl
from typing import Any
from urllib import request


class SiliconFlowClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.deepseek.com/chat/completions",
        timeout: float = 30.0,
        verify_ssl: bool = True,
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        if self.verify_ssl:
            self._opener = request.build_opener()
        else:
            ssl_context = ssl._create_unverified_context()
            self._opener = request.build_opener(
                request.HTTPSHandler(context=ssl_context)
            )

    def build_payload(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        return {"model": self.model, "messages": messages}

    def chat(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        payload = self.build_payload(messages)
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(
            self.base_url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "Connection": "keep-alive",
            },
            method="POST",
        )
        with self._opener.open(req, timeout=self.timeout) as response:
            body = response.read().decode("utf-8")
        return json.loads(body)

    @staticmethod
    def extract_message_content(response_data: dict[str, Any]) -> str:
        return response_data["choices"][0]["message"]["content"]
