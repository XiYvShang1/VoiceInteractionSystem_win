from __future__ import annotations

import threading

from VoiceInteractionSystem_win.src.agent.response_parser import RobotResponse
from VoiceInteractionSystem_win.src.runtime.robot_state import is_safe_for_arm_actions


def _resolve_execution_kind(response: RobotResponse) -> str:
    has_actions = bool(response.actions)
    has_audio_file = bool(response.audio_file)
    has_speech = bool(response.speech_text)

    if has_actions and has_audio_file:
        return "fixed_combo"
    if has_actions and has_speech:
        return "action_and_voice"
    if has_actions:
        return "action_only"
    return "voice_only"


def execute_response(
    response: RobotResponse,
    arm_controller=None,
    audio_controller=None,
    loco_controller=None,
    dry_run: bool = True,
    runtime_state: dict | None = None,
) -> dict:
    executed_actions = []
    audio_result = None
    execution_kind = _resolve_execution_kind(response)
    safe_for_actions = (
        True if runtime_state is None else is_safe_for_arm_actions(runtime_state)
    )

    def run_audio() -> None:
        nonlocal audio_result
        if execution_kind == "action_only":
            return
        if dry_run:
            audio_result = {
                "text": response.speech_text,
                "audio_file": response.audio_file,
                "mode": "dry-run",
            }
            return
        if audio_controller is None:
            audio_result = {
                "text": response.speech_text,
                "audio_file": response.audio_file,
                "mode": "skipped",
                "reason": "audio_controller_missing",
            }
            return
        if response.audio_file:
            audio_result = audio_controller.play_audio_file(response.audio_file)
            return
        if response.speech_text:
            audio_result = audio_controller.speak_text(response.speech_text)

    audio_thread = None
    if execution_kind in {"voice_only", "action_and_voice", "fixed_combo"}:
        audio_thread = threading.Thread(target=run_audio, daemon=True)
        audio_thread.start()

    for action in response.actions:
        if action.type not in {"arm_action", "loco_command"}:
            continue

        if action.type == "loco_command":
            if dry_run:
                executed_actions.append(
                    {"name": action.name, "mode": "dry-run", "type": "loco_command"}
                )
                continue
            if loco_controller is None:
                raise RuntimeError("loco_controller is required for loco execution")
            executed_actions.append(loco_controller.execute_command(action.name))
            continue

        if not safe_for_actions:
            executed_actions.append(
                {
                    "name": action.name,
                    "mode": "blocked",
                    "reason": "unsafe_runtime_state",
                }
            )
            continue

        if dry_run:
            executed_actions.append(
                {
                    "name": action.name,
                    "mode": "dry-run",
                    "auto_release_arm": response.execution.auto_release_arm,
                }
            )
            continue

        if arm_controller is None:
            raise RuntimeError("arm_controller is required for real execution")

        executed_actions.append(
            arm_controller.execute_action(
                action.name,
                auto_release_arm=response.execution.auto_release_arm,
            )
        )

    if audio_thread is not None:
        audio_thread.join()

    return {
        "mode": "dry-run" if dry_run else "real-run",
        "kind": execution_kind,
        "actions": executed_actions,
        "audio": audio_result,
        "safe_for_actions": safe_for_actions,
    }
