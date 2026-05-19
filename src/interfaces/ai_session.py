from __future__ import annotations

import json

from VoiceInteractionSystem_win.src.agent.context_manager import ContextManager
from VoiceInteractionSystem_win.src.agent.response_parser import parse_robot_response


SESSION_TIMEOUT_SECONDS = 300.0


def run_ai_mode(
    *,
    runtime,
    client,
    system_prompt: str,
    is_exit_text,
    handle_volume_command,
    enforce_policy,
) -> None:
    context = ContextManager(max_turns=6, timeout_seconds=SESSION_TIMEOUT_SECONDS)
    print("[AI 交互] 已进入 AI 模式。输入 back 返回主菜单。")

    while True:
        if context.is_timed_out():
            print("[系统] 5 分钟无对话，自动退出 AI 模式")
            return

        try:
            user_text = input("AI> ").strip()
        except KeyboardInterrupt:
            print("\n[系统] 用户中断，退出 AI 模式")
            return

        if not user_text:
            continue
        if user_text in {"back", "b"}:
            return
        if is_exit_text(user_text, context):
            print("[系统] 会话结束")
            return

        handled, message = handle_volume_command(runtime, user_text)
        if handled:
            print(message)
            context.touch()
            continue

        context.add_turn("user", user_text)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "system", "content": runtime.build_runtime_context_text()},
        ] + context.build_messages()
        response_data = client.chat(messages)
        raw_content = client.extract_message_content(response_data)
        payload = (
            json.loads(raw_content) if isinstance(raw_content, str) else raw_content
        )
        enforce_policy(payload)
        parsed = parse_robot_response(payload)
        context.add_turn("assistant", parsed.reply_text)
        result = runtime.execute_payload(payload)
        mode = "speech_only" if not parsed.actions else "user_specified_combo"
        print(f"机器人：{parsed.reply_text}")
        print(f"[模式] {mode}")
        print(f"[执行] {result}")
