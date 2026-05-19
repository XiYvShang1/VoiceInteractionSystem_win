from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


CURRENT_FILE = Path(__file__).resolve()
WORKSPACE_ROOT = CURRENT_FILE.parents[3]
SDK_ROOT = WORKSPACE_ROOT / "unitree-g1-sdk-python" / "unitree_sdk2_python"
ENV_SDK_ROOT = os.environ.get("UNITREE_SDK2_PYTHON_PATH")

path_candidates = [WORKSPACE_ROOT, SDK_ROOT]
if ENV_SDK_ROOT:
    path_candidates.insert(0, Path(ENV_SDK_ROOT))

for candidate in path_candidates:
    candidate_str = str(candidate)
    if candidate_str not in sys.path:
        sys.path.insert(0, candidate_str)


ROOT_DIR = Path(__file__).resolve().parents[2]
ACTION_REGISTRY_PATH = ROOT_DIR / "config" / "actions.json"


def load_arm_action_registry() -> dict[str, dict]:
    with ACTION_REGISTRY_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return {item["name"]: item for item in data["arm_actions"]}


class ArmActionController:
    def __init__(self):
        self.client: Any | None = None
        self.registry = load_arm_action_registry()

    def init(self) -> None:
        from unitree_sdk2py.g1.arm.g1_arm_action_client import G1ArmActionClient

        self.client = G1ArmActionClient()
        self.client.SetTimeout(10.0)
        self.client.Init()

    def execute_action(self, action_name: str, auto_release_arm: bool = False) -> dict:
        if action_name not in self.registry:
            raise ValueError(f"Unknown arm action: {action_name}")
        if self.client is None:
            raise RuntimeError("ArmActionController is not initialized")

        action_id = self.registry[action_name]["id"]
        ret = self.client.ExecuteAction(action_id)
        result = {"action_name": action_name, "ret": ret}

        if auto_release_arm and action_name != "release arm":
            release_id = self.registry["release arm"]["id"]
            result["release_ret"] = self.client.ExecuteAction(release_id)

        return result
