from __future__ import annotations

import time
from collections import deque
from typing import Deque


class ContextManager:
    def __init__(self, max_turns: int = 6, timeout_seconds: float = 30.0):
        self.max_turns = max_turns
        self.timeout_seconds = timeout_seconds
        self._history: Deque[dict[str, str]] = deque(maxlen=max_turns * 2)
        self.exit_phrases = {
            "结束对话",
            "退出语音模式",
            "停止互动",
            "退出互动",
            "退下",
            "再见",
        }
        self.last_activity_at = time.monotonic()

    def add_turn(self, role: str, content: str) -> None:
        self._history.append({"role": role, "content": content})
        self.touch()

    def build_messages(self) -> list[dict[str, str]]:
        return list(self._history)

    def should_end_session(self, text: str) -> bool:
        return text.strip() in self.exit_phrases

    def touch(self) -> None:
        self.last_activity_at = time.monotonic()

    def is_timed_out(self) -> bool:
        return (time.monotonic() - self.last_activity_at) > self.timeout_seconds
