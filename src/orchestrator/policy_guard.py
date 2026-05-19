from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from VoiceInteractionSystem_win.src.robot.command_catalog import LOCO_COMMANDS


class PolicyViolationError(ValueError):
    pass


ROOT_DIR = Path(__file__).resolve().parents[2]
ACTION_REGISTRY_PATH = ROOT_DIR / "config" / "actions.json"


def load_action_registry() -> dict[str, dict[str, Any]]:
    with ACTION_REGISTRY_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return {item["name"]: item for item in data["arm_actions"]}


def enforce_policy(payload: dict[str, Any]) -> dict[str, Any]:
    registry = load_action_registry()
    allowed_action_types = {"arm_action", "loco_command"}

    for action in payload.get("actions", []):
        action_type = action.get("type")
        if action_type not in allowed_action_types:
            raise PolicyViolationError(f"Unsupported action type: {action_type}")

        action_name = action.get("name")
        if action_type == "arm_action" and action_name not in registry:
            raise PolicyViolationError(f"Unknown arm action: {action_name}")
        if action_type == "loco_command" and action_name not in LOCO_COMMANDS:
            raise PolicyViolationError(f"Unknown loco command: {action_name}")

        action.pop("safe", None)

    return payload
