from __future__ import annotations

from typing import Any


def build_robot_payload(
    *,
    reply_text: str,
    speech_text: str,
    actions: list[dict[str, Any]] | None = None,
    audio_file: str = "",
    auto_release_arm: bool = False,
    end_session: bool = False,
) -> dict[str, Any]:
    return {
        "reply_text": reply_text,
        "speech_text": speech_text,
        "audio_file": audio_file,
        "actions": actions or [],
        "auto_release_arm": auto_release_arm,
        "end_session": end_session,
    }
