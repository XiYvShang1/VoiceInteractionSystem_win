from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
from pathlib import Path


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

from VoiceInteractionSystem_win.src.agent.response_parser import parse_robot_response
from VoiceInteractionSystem_win.src.orchestrator.executor import execute_response
from VoiceInteractionSystem_win.src.robot.arm_actions import ArmActionController
from VoiceInteractionSystem_win.src.interfaces.windows_console import DIRECTION_OPTIONS
from VoiceInteractionSystem_win.src.robot.audio_output import AudioOutputController
from VoiceInteractionSystem_win.src.robot.loco_actions import LocoActionController
from VoiceInteractionSystem_win.src.runtime.asr_listener import AsrListener
from VoiceInteractionSystem_win.src.runtime.audio_settings import (
    read_audio_settings,
    write_audio_settings,
)
from VoiceInteractionSystem_win.src.runtime.robot_state import (
    publish_robot_runtime_state,
    read_robot_runtime_state,
)


class RobotStartupError(RuntimeError):
    def __init__(self, step: str, diagnostics: list[dict], cause: Exception):
        self.step = step
        self.diagnostics = diagnostics
        self.cause = cause
        super().__init__(f"startup step failed: {step}: {cause}")


class RobotRuntime:
    def __init__(self, root: Path, robot_config: dict):
        self.root = root
        self.robot_config = dict(robot_config)
        self.target_ip = str(robot_config.get("target_ip") or "").strip()
        self.local_ip = str(robot_config.get("local_ip") or "").strip()
        self.network_interface = str(
            robot_config.get("network_interface") or ""
        ).strip()
        self.state_poll_interval = float(robot_config.get("state_poll_interval", 0.5))
        self.default_volume = int(robot_config.get("default_volume", 50))
        self.asr_poll_interval = float(robot_config.get("asr_poll_interval", 0.2))
        self.resolved_interface = ""

        self.loco_controller = LocoActionController()
        self.arm_controller = ArmActionController()
        self.audio_controller = AudioOutputController(
            default_volume=self.default_volume
        )
        self.asr_listener = AsrListener(
            root=self.root, poll_interval=self.asr_poll_interval
        )

        self._stop_event = threading.Event()
        self._state_thread: threading.Thread | None = None
        self._state_lock = threading.Lock()
        self._runtime_state = read_robot_runtime_state(root)
        self._startup_diagnostics: list[dict] = []

    def start(self) -> None:
        self._startup_diagnostics = []
        self._run_startup_step(
            "DDS 通道初始化",
            self._initialize_channel,
            lambda: f"interface={self.resolved_interface or 'auto'}",
        )
        self._run_startup_step(
            "LocoClient 初始化",
            self.loco_controller.init,
            lambda: "high-level loco ready",
        )
        self._run_startup_step(
            "ArmActionClient 初始化",
            self.arm_controller.init,
            lambda: "arm action ready",
        )
        self._run_startup_step(
            "AudioClient 初始化",
            self.audio_controller.init,
            lambda: f"default_volume={self.default_volume}",
        )

        settings = read_audio_settings(self.root)
        self._run_startup_step(
            "音量配置载入",
            lambda: self.audio_controller.set_default_volume(
                settings.get("volume", self.default_volume)
            ),
            lambda: f"volume={settings.get('volume', self.default_volume)}",
        )

        self._run_startup_step(
            "ASR 订阅器初始化",
            self.asr_listener.init,
            lambda: "topic=rt/audio_msg",
        )
        self._run_startup_step(
            "ASR 监听线程启动",
            self.asr_listener.start,
            lambda: f"poll_interval={self.asr_poll_interval}",
        )
        self._run_startup_step(
            "机器人状态首帧读取",
            self.refresh_state_once,
            self._build_state_check_detail,
        )

        self._state_thread = threading.Thread(target=self._state_loop, daemon=True)
        self._state_thread.start()
        self._record_startup_check(
            "状态轮询线程启动",
            True,
            f"interval={self.state_poll_interval}",
        )

    def stop(self) -> None:
        self._stop_event.set()
        if self._state_thread is not None:
            self._state_thread.join(timeout=2.0)
        self.asr_listener.stop()

    def get_runtime_state(self) -> dict:
        with self._state_lock:
            return dict(self._runtime_state)

    def get_latest_asr(self) -> dict | None:
        return self.asr_listener.get_latest_record()

    def get_asr_status(self) -> dict:
        return self.asr_listener.get_status()

    def get_direction_options(self):
        return DIRECTION_OPTIONS

    def get_startup_diagnostics(self) -> list[dict]:
        return [dict(item) for item in self._startup_diagnostics]

    def set_volume(self, volume: int) -> dict:
        self.audio_controller.set_default_volume(volume)
        write_audio_settings(self.root, {"volume": int(volume)})
        return {"volume": int(volume)}

    def execute_payload(self, payload: dict) -> dict:
        parsed = parse_robot_response(payload)
        return execute_response(
            parsed,
            arm_controller=self.arm_controller,
            audio_controller=self.audio_controller,
            loco_controller=self.loco_controller,
            dry_run=False,
            runtime_state=self.get_runtime_state(),
        )

    def build_runtime_context_text(self) -> str:
        state = self.get_runtime_state()
        audio_settings = read_audio_settings(self.root)
        return (
            "当前机器人运行状态：\n"
            f"- fsm_id: {state.get('fsm_id')}\n"
            f"- fsm_label: {state.get('fsm_label')}\n"
            f"- safe_for_arm_actions: {state.get('safe_for_arm_actions')}\n"
            f"- allow_voice_only: {state.get('allow_voice_only', True)}\n"
            f"- volume: {audio_settings.get('volume', self.default_volume)}\n"
            "规则：当 safe_for_arm_actions=false 时，只允许语音互动，不允许输出动作。"
        )

    def refresh_state_once(self) -> dict:
        state = publish_robot_runtime_state(
            self.root,
            loco_client=self.loco_controller.get_client(),
            dry_run=False,
        )
        with self._state_lock:
            self._runtime_state = state
        return state

    def _initialize_channel(self) -> None:
        from unitree_sdk2py.core.channel import ChannelFactoryInitialize

        interface = self._resolve_network_interface()
        self.resolved_interface = interface
        ChannelFactoryInitialize(0, interface)

    def _record_startup_check(self, name: str, ok: bool, detail: str = "") -> None:
        self._startup_diagnostics.append(
            {"name": name, "ok": bool(ok), "detail": str(detail or "")}
        )

    def _run_startup_step(self, name: str, callback, detail_builder=None):
        try:
            result = callback()
        except Exception as exc:
            self._record_startup_check(name, False, str(exc))
            raise RobotStartupError(name, self.get_startup_diagnostics(), exc) from exc

        detail = ""
        if detail_builder is not None:
            try:
                detail = (
                    str(detail_builder())
                    if callable(detail_builder)
                    else str(detail_builder)
                )
            except Exception:
                detail = ""
        self._record_startup_check(name, True, detail)
        return result

    def _build_state_check_detail(self) -> str:
        state = self.get_runtime_state()
        return (
            f"fsm={state.get('fsm_id')}"
            f", label={state.get('fsm_label')}"
            f", safe_for_arm_actions={state.get('safe_for_arm_actions')}"
        )

    def _state_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.refresh_state_once()
            except Exception:
                pass
            time.sleep(self.state_poll_interval)

    def _resolve_network_interface(self) -> str:
        if self.network_interface:
            return self.network_interface
        if self.local_ip:
            return self.local_ip

        detected = detect_local_interface_ip(self.target_ip)
        if detected:
            return detected

        raise RuntimeError(
            "未能自动确定 Windows 本机 DDS 接口，请在 config/runtime.local.json 中设置 robot.local_ip 或 robot.network_interface"
        )


def load_runtime_config(config_path: Path) -> dict:
    with config_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def detect_local_interface_ip(target_ip: str) -> str:
    target_ip = str(target_ip or "").strip()
    if not target_ip:
        return ""

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect((target_ip, 80))
            local_ip = sock.getsockname()[0]
            return str(local_ip or "")
    except OSError:
        return ""
