from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass
class ActionCommand:
    type: str
    name: str


@dataclass
class ExecutionOptions:
    auto_release_arm: bool = False


@dataclass
class SessionDirective:
    end_session: bool = False


@dataclass
class RobotResponse:
    reply_text: str
    speech_text: str
    audio_file: str
    actions: list[ActionCommand]
    execution: ExecutionOptions
    session: SessionDirective


def _load_payload(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, str):
        return json.loads(payload)
    raise TypeError(f"Unsupported payload type: {type(payload)!r}")


def parse_robot_response(payload: Any) -> RobotResponse:
    data = _load_payload(payload)
    actions = [
        ActionCommand(type=item["type"], name=item["name"])
        for item in data.get("actions", [])
    ]
    execution_data = data.get("execution") or {}
    session_data = data.get("session") or {}

    auto_release_arm = data.get("auto_release_arm")
    if auto_release_arm is None:
        auto_release_arm = execution_data.get("auto_release_arm", False)

    end_session = data.get("end_session")
    if end_session is None:
        end_session = session_data.get("end_session", False)

    return RobotResponse(
        reply_text=str(data.get("reply_text", "")),
        speech_text=str(data.get("speech_text", "")),
        audio_file=str(data.get("audio_file", "")),
        actions=actions,
        execution=ExecutionOptions(auto_release_arm=bool(auto_release_arm)),
        session=SessionDirective(end_session=bool(end_session)),
    )
