from __future__ import annotations

import json
import re
import threading
import time
from queue import Empty, Queue

from VoiceInteractionSystem_win.src.agent.context_manager import ContextManager
from VoiceInteractionSystem_win.src.agent.response_parser import parse_robot_response
from VoiceInteractionSystem_win.src.orchestrator.policy_guard import enforce_policy


SESSION_TIMEOUT_SECONDS = 300.0


def build_asr_event_key(record: dict) -> str:
    text = str(record.get("text", "")).strip()
    received_at = str(record.get("received_at", "")).strip()
    return f"{received_at}::{text}" if received_at else text


def should_process_asr_record(
    record: dict,
    last_seen_key: str | None,
    min_confidence: float = 0.45,
    allow_interim: bool = False,
) -> tuple[bool, str]:
    if not record:
        return False, "missing_record"

    text = str(record.get("text", "")).strip()
    if not text:
        return False, "empty_text"

    event_key = build_asr_event_key(record)
    if last_seen_key is not None and event_key == last_seen_key:
        return False, "duplicate"

    raw = record.get("raw") or {}
    if raw.get("is_final") is False and not allow_interim:
        return False, "interim_result"

    confidence = raw.get("confidence")
    if confidence is not None:
        try:
            if float(confidence) < min_confidence:
                return False, "low_confidence"
        except (TypeError, ValueError):
            pass

    if not re.sub(r"[\W_]+", "", text, flags=re.UNICODE):
        return False, "punctuation_only"

    return True, "accepted"


def _start_console_listener(prompt: str = "语音交互命令> ") -> Queue:
    command_queue: Queue = Queue()

    def _reader() -> None:
        while True:
            try:
                text = input(prompt).strip()
            except (EOFError, KeyboardInterrupt):
                command_queue.put("back")
                return
            command_queue.put(text)

    thread = threading.Thread(target=_reader, daemon=True)
    thread.start()
    return command_queue


def poll_console_command(command_queue: Queue) -> str | None:
    try:
        return command_queue.get_nowait()
    except Empty:
        return None


def build_ai_payload_from_text(
    *, runtime, client, system_prompt: str, text: str
) -> tuple[dict, str]:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "system", "content": runtime.build_runtime_context_text()},
        {"role": "user", "content": text},
    ]
    response_data = client.chat(messages)
    raw_content = client.extract_message_content(response_data)
    payload = json.loads(raw_content) if isinstance(raw_content, str) else raw_content
    enforce_policy(payload)
    return payload, "windows-voice-ai"


def process_voice_text(
    *,
    runtime,
    client,
    system_prompt: str,
    text: str,
) -> dict:
    payload, _ = build_ai_payload_from_text(
        runtime=runtime,
        client=client,
        system_prompt=system_prompt,
        text=text,
    )
    parsed = parse_robot_response(payload)
    result = runtime.execute_payload(payload)
    mode = "speech_only" if not parsed.actions else "user_specified_combo"
    return {
        "mode": mode,
        "reply_text": parsed.reply_text,
        "execute_result": result,
    }


def run_voice_ai_mode(
    *,
    runtime,
    client,
    system_prompt: str,
    is_exit_text,
    handle_volume_command,
    allow_manual_loco: bool = False,
) -> None:
    print("[语音交互] 已进入语音交互模式。输入 back 返回主菜单。")
    print("[说明] 当前模式会直接读取 Windows 本机订阅到的官方 ASR 最新结果。")
    print("[说明] 检测到新的 final ASR 文本后，会自动交给 AI；输入 back 可退出。")
    print(
        "[说明] 输入 status 可查看当前 ASR 监听状态；输入 volum:50 或 volume:50 可调节音量。"
    )
    print(
        "[说明] 输入 voice off/on 可关闭或开启 ASR -> AI 自动交互；输入 interim on/off 可控制是否接受非 final ASR。"
    )
    context = ContextManager(max_turns=6, timeout_seconds=SESSION_TIMEOUT_SECONDS)
    command_queue = _start_console_listener()
    last_seen_key = None
    auto_ai_enabled = True
    allow_interim_asr = True
    min_confidence = 0.45
    movable_fsm_ids = {500, 501, 801, 802}

    while True:
        if context.is_timed_out():
            print("[系统] 5 分钟无新的语音或控制输入，自动退出语音交互模式")
            return

        user_text = poll_console_command(command_queue)
        if user_text is not None:
            if user_text in {"back", "b"}:
                return
            if user_text and user_text.lower() in {"q", "quit", "exit"}:
                return
            normalized = user_text.strip().lower()
            if allow_manual_loco and normalized == "x":
                state = runtime.get_runtime_state()
                fsm_id = state.get("fsm_id")
                if fsm_id not in movable_fsm_ids:
                    print(
                        f"[拦截] 当前 FSM={fsm_id} 不在可移动模式，请先切到 500 / 501 / 801 / 802。"
                    )
                    context.touch()
                    continue
                result = runtime.loco_controller.stop_move()
                print(f"[下身控制] 停止移动 | {result}")
                context.touch()
                continue
            if allow_manual_loco:
                selected_direction = next(
                    (
                        item
                        for item in runtime.get_direction_options()
                        if item.key == normalized
                    ),
                    None,
                )
                if selected_direction is not None:
                    state = runtime.get_runtime_state()
                    fsm_id = state.get("fsm_id")
                    if fsm_id not in movable_fsm_ids:
                        print(
                            f"[拦截] 当前 FSM={fsm_id} 不在可移动模式，请先切到 500 / 501 / 801 / 802。"
                        )
                        context.touch()
                        continue
                    result = runtime.loco_controller.move(
                        selected_direction.vx,
                        selected_direction.vy,
                        selected_direction.vyaw,
                        continuous=selected_direction.continuous,
                    )
                    print(f"[下身控制] {selected_direction.label} | {result}")
                    context.touch()
                    continue
            if normalized in {"voice off", "asr off"}:
                auto_ai_enabled = False
                print("[语音交互] 已关闭 ASR -> AI 自动交互，仅继续监听 ASR。")
                context.touch()
                continue
            if normalized in {"voice on", "asr on"}:
                auto_ai_enabled = True
                print("[语音交互] 已开启 ASR -> AI 自动交互。")
                context.touch()
                continue
            if normalized == "voice toggle":
                auto_ai_enabled = not auto_ai_enabled
                print(
                    f"[语音交互] ASR -> AI 自动交互已{'开启' if auto_ai_enabled else '关闭'}。"
                )
                context.touch()
                continue
            if normalized == "interim on":
                allow_interim_asr = True
                print("[语音交互] 已允许非 final ASR 参与交互。")
                context.touch()
                continue
            if normalized == "interim off":
                allow_interim_asr = False
                print("[语音交互] 已关闭非 final ASR 参与交互，仅接受 final 结果。")
                context.touch()
                continue
            if user_text == "status":
                asr_status = runtime.get_asr_status()
                latest = asr_status.get("latest_record") or {}
                latest_text = str(latest.get("text") or "").strip() or "<none>"
                latest_time = str(latest.get("received_at") or "").strip() or "<none>"
                print(
                    "[ASR状态] "
                    f"received_count={asr_status.get('received_count', 0)} | "
                    f"play_state_count={asr_status.get('play_state_count', 0)} | "
                    f"last_play_state={asr_status.get('last_play_state')} | "
                    f"auto_ai_enabled={auto_ai_enabled} | "
                    f"allow_interim_asr={allow_interim_asr} | "
                    f"min_confidence={min_confidence} | "
                    f"latest_text={latest_text} | "
                    f"latest_time={latest_time}"
                )
                if asr_status.get("last_error"):
                    print(f"[ASR状态] last_error={asr_status['last_error']}")
                if asr_status.get("last_raw_message"):
                    print(f"[ASR状态] last_raw={asr_status['last_raw_message']}")
                context.touch()
                continue
            handled, message = handle_volume_command(runtime, user_text)
            if handled:
                print(message)
                context.touch()
                continue

        asr = runtime.get_latest_asr()
        if asr is None:
            time.sleep(0.3)
            continue

        should_process, reason = should_process_asr_record(
            asr,
            last_seen_key=last_seen_key,
            min_confidence=min_confidence,
            allow_interim=allow_interim_asr,
        )
        if not should_process:
            time.sleep(0.2 if reason in {"duplicate", "interim_result"} else 0.3)
            continue

        last_seen_key = build_asr_event_key(asr)
        text = asr.get("text", "").strip()
        print(f"[ASR] {text}")

        if not auto_ai_enabled:
            print("[语音交互] 当前已关闭 ASR -> AI 自动交互，本条语音仅记录不执行。")
            context.touch()
            time.sleep(0.1)
            continue

        if is_exit_text(text, context):
            print("[系统] 收到语音退出指令，退出语音交互模式")
            return

        result = process_voice_text(
            runtime=runtime,
            client=client,
            system_prompt=system_prompt,
            text=text,
        )
        context.add_turn("user", text)
        context.add_turn("assistant", result["reply_text"])
        print(f"机器人：{result['reply_text']}")
        print(f"[模式] {result['mode']}")
        print(f"[执行] {result['execute_result']}")
        time.sleep(0.1)
