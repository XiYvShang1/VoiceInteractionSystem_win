from __future__ import annotations

import json
import os
import sys
import threading
import time
from datetime import datetime, timezone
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


def build_asr_record(
    text: str, source: str = "official_asr", raw: dict | None = None
) -> dict:
    return {
        "text": text,
        "source": source,
        "received_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "raw": raw or {},
    }


def write_latest_asr(root: Path, record: dict) -> Path:
    runtime_dir = root / "runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    target = runtime_dir / "asr_latest.json"
    target.write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return target


def read_latest_asr(root: Path) -> dict | None:
    target = root / "runtime" / "asr_latest.json"
    if not target.exists():
        return None
    return json.loads(target.read_text(encoding="utf-8"))


class AsrListener:
    def __init__(self, root: Path, poll_interval: float = 0.2):
        self.root = root
        self.poll_interval = poll_interval
        self._subscriber = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._latest_record: dict | None = read_latest_asr(root)
        self._last_error = ""
        self._last_raw_message = ""
        self._received_count = 0
        self._play_state_count = 0
        self._last_play_state = None

    def init(self) -> None:
        from unitree_sdk2py.core.channel import ChannelSubscriber
        from unitree_sdk2py.idl.std_msgs.msg.dds_ import String_

        self._subscriber = ChannelSubscriber("rt/audio_msg", String_)
        self._subscriber.Init()

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def get_latest_record(self) -> dict | None:
        with self._lock:
            return dict(self._latest_record) if self._latest_record else None

    def get_status(self) -> dict:
        with self._lock:
            latest = dict(self._latest_record) if self._latest_record else None
            return {
                "latest_record": latest,
                "last_error": self._last_error,
                "last_raw_message": self._last_raw_message,
                "received_count": self._received_count,
                "play_state_count": self._play_state_count,
                "last_play_state": self._last_play_state,
            }

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                updated = self._poll_once()
            except Exception as exc:
                with self._lock:
                    self._last_error = str(exc)
                updated = False
            time.sleep(0.05 if updated else self.poll_interval)

    def _poll_once(self) -> bool:
        if self._subscriber is None:
            return False

        message = self._subscriber.Read(0)
        if message is None:
            return False

        raw_text = str(getattr(message, "data", "") or "")
        with self._lock:
            self._last_raw_message = raw_text
            self._received_count += 1

        try:
            raw = json.loads(raw_text)
        except Exception:
            with self._lock:
                self._last_error = "rt/audio_msg is not valid JSON"
            return False

        text = str(raw.get("text", "")).strip()
        if "play_state" in raw and not text:
            with self._lock:
                self._play_state_count += 1
                self._last_play_state = raw.get("play_state")
                self._last_error = ""
            return False

        if not text:
            with self._lock:
                self._last_error = "rt/audio_msg missing text"
            return False

        record = build_asr_record(text=text, raw=raw)
        write_latest_asr(self.root, record)
        with self._lock:
            self._latest_record = record
            self._last_error = ""
        return True
