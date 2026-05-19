from __future__ import annotations

import json
from pathlib import Path

from VoiceInteractionSystem_win.src.protocol.payloads import build_robot_payload


def load_preset_triggers(config_dir: Path) -> list[dict]:
    path = config_dir / "preset_triggers.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("presets", [])


def detect_preset_trigger(text: str, presets: list[dict]) -> bool:
    return any(
        any(word in text for word in preset.get("triggers", [])) for preset in presets
    )


def build_preset_command(trigger_text: str, presets: list[dict]) -> dict:
    for preset in presets:
        if any(word in trigger_text for word in preset.get("triggers", [])):
            payload = build_robot_payload(
                reply_text=preset.get("reply_text", ""),
                speech_text=preset.get("speech_text", ""),
                actions=preset.get("actions", []),
                audio_file=preset.get("audio_file", ""),
                auto_release_arm=bool(preset.get("auto_release_arm", False)),
                end_session=bool(preset.get("end_session", False)),
            )
            payload["source_trigger"] = trigger_text
            return payload
    raise ValueError(f"No preset matched trigger: {trigger_text}")


def run_preset_menu(runtime, presets: list[dict]) -> None:
    print("\n固定表演列表：")
    for idx, preset in enumerate(presets, start=1):
        print(
            f"- 编号 {idx} | 名称：{preset.get('name')} | 触发词：{', '.join(preset.get('triggers', []))}"
        )
    print("[提示] 输入编号触发固定表演；输入 back 返回主菜单。")
    while True:
        user_text = input("固定表演> ").strip()
        if user_text in {"back", "b"}:
            return
        try:
            index = int(user_text) - 1
        except ValueError:
            print("[未匹配] 请输入编号。")
            continue
        if index < 0 or index >= len(presets):
            print("[未匹配] 编号超出范围。")
            continue
        trigger = presets[index]["triggers"][0]
        payload = build_preset_command(trigger, presets)
        result = runtime.execute_payload(payload)
        print(f"机器人：{payload.get('reply_text', '')}")
        print("[模式] fixed_combo")
        print(f"[执行] {result}")
        return
