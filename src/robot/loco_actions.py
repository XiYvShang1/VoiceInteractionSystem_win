from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from VoiceInteractionSystem_win.src.robot.command_catalog import LOCO_COMMAND_SPECS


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


class LocoActionController:
    def __init__(self):
        self.client: Any | None = None
        self.linear_step = 0.2
        self.lateral_step = 0.15
        self.yaw_step = 0.25

    def init(self) -> None:
        from unitree_sdk2py.g1.loco.g1_loco_client import LocoClient

        self.client = LocoClient()
        self.client.SetTimeout(10.0)
        self.client.Init()

    def execute_command(self, command_name: str) -> dict:
        if self.client is None:
            raise RuntimeError("LocoActionController is not initialized")

        command_spec = LOCO_COMMAND_SPECS.get(command_name)
        if command_spec is None:
            raise ValueError(f"Unknown loco command: {command_name}")

        method_name = command_spec["method"]
        callback = getattr(self.client, method_name, None) if method_name else None
        if callback is not None:
            ret = callback(0) if command_name == "balance stand" else callback()
            return {"command_name": command_name, "ret": ret}

        if command_spec["kind"] == "expert" and hasattr(self.client, "SetFsmId"):
            ret = self.client.SetFsmId(command_spec["fsm_id"])
            return {
                "command_name": command_name,
                "ret": ret,
                "fallback": "SetFsmId",
                "fsm_id": command_spec["fsm_id"],
            }

        raise AttributeError(f"Loco client does not support command: {command_name}")

    def get_client(self):
        if self.client is None:
            raise RuntimeError("LocoActionController is not initialized")
        return self.client

    def move(self, vx: float, vy: float, vyaw: float, continuous: bool = False) -> dict:
        client = self.get_client()
        if hasattr(client, "ContinuousGait"):
            try:
                client.ContinuousGait(bool(continuous))
            except Exception:
                pass
        if not hasattr(client, "Move"):
            raise AttributeError("Loco client does not support Move")
        ret = client.Move(vx, vy, vyaw, continuous)
        return {
            "command_name": "move",
            "ret": ret,
            "velocity": {"vx": vx, "vy": vy, "vyaw": vyaw},
            "continuous": continuous,
        }

    def stop_move(self) -> dict:
        client = self.get_client()
        if not hasattr(client, "StopMove"):
            raise AttributeError("Loco client does not support StopMove")
        ret = client.StopMove()
        return {"command_name": "stop_move", "ret": ret}
