from __future__ import annotations

import json
import os
import sys
from pathlib import Path

try:
    from unitree_sdk2py.g1.loco.g1_loco_api import ROBOT_API_ID_LOCO_GET_FSM_ID
except Exception:
    ROBOT_API_ID_LOCO_GET_FSM_ID = 7001


SAFE_ARM_FSM_IDS = {4, 500, 501, 801, 802}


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


def is_safe_for_arm_actions(runtime_state: dict) -> bool:
    fsm_id = runtime_state.get("fsm_id")
    safe_flag = runtime_state.get("safe_for_arm_actions")
    if isinstance(safe_flag, bool):
        return safe_flag
    return fsm_id in SAFE_ARM_FSM_IDS


def write_robot_runtime_state(root: Path, state: dict) -> Path:
    runtime_dir = root / "runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    target = runtime_dir / "robot_state.json"
    target.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def read_robot_runtime_state(root: Path) -> dict:
    target = root / "runtime" / "robot_state.json"
    if not target.exists():
        return {
            "fsm_id": None,
            "fsm_label": "未知",
            "safe_for_arm_actions": False,
            "allow_voice_only": True,
        }
    return json.loads(target.read_text(encoding="utf-8"))


def get_fsm_label(fsm_id):
    labels = {
        0: "零力矩",
        1: "阻尼",
        2: "位控下蹲",
        3: "位控落座",
        4: "锁定站立",
        500: "常规运控",
        501: "常规运控-3DoF 腰部",
        702: "躺起",
        706: "平衡下蹲/蹲起",
        801: "走跑运控",
        802: "走跑运控(新)",
    }
    return labels.get(fsm_id, f"未知({fsm_id})")


def publish_robot_runtime_state(
    root: Path, loco_client=None, dry_run: bool = True
) -> dict:
    if dry_run or loco_client is None:
        state = {
            "fsm_id": 500,
            "fsm_label": "常规运控",
            "safe_for_arm_actions": True,
            "allow_voice_only": False,
        }
        write_robot_runtime_state(root, state)
        return state

    code, data = read_fsm_id_compat(loco_client)
    fsm_id = extract_value_compat(loco_client, data) if code == 0 else None
    safe_flag = fsm_id in SAFE_ARM_FSM_IDS
    state = {
        "fsm_id": fsm_id,
        "fsm_label": get_fsm_label(fsm_id),
        "safe_for_arm_actions": safe_flag,
        "allow_voice_only": not safe_flag,
    }
    write_robot_runtime_state(root, state)
    return state


def read_fsm_id_compat(loco_client):
    if hasattr(loco_client, "GetFsmId"):
        return loco_client.GetFsmId()
    if hasattr(loco_client, "_Call"):
        return loco_client._Call(ROBOT_API_ID_LOCO_GET_FSM_ID, "{}")
    return -1, None


def extract_value_compat(loco_client, data):
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            return data
    if hasattr(loco_client, "ExtractValue"):
        return loco_client.ExtractValue(data)
    if isinstance(data, dict):
        for key in ("data", "value", "fsm_id", "fsm_mode"):
            if key in data:
                return data[key]
    return data
