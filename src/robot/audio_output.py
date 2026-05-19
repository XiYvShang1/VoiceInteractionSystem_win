from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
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


class AudioOutputController:
    def __init__(self, speaker_id: int = 0, default_volume: int = 50):
        self.speaker_id = speaker_id
        self.default_volume = default_volume
        self.client: Any | None = None

    def set_default_volume(self, volume: int) -> None:
        self.default_volume = int(volume)

    def init(self) -> None:
        from unitree_sdk2py.g1.audio.g1_audio_client import AudioClient

        self.client = AudioClient()
        self.client.SetTimeout(10.0)
        self.client.Init()

    def speak_text(self, text: str, speaker_id: int | None = None) -> dict:
        if self.client is None:
            raise RuntimeError("AudioOutputController is not initialized")

        actual_speaker = self.speaker_id if speaker_id is None else speaker_id
        if hasattr(self.client, "SetVolume"):
            self.client.SetVolume(self.default_volume)
        ret = self.client.TtsMaker(text, actual_speaker)
        return {
            "text": text,
            "speaker_id": actual_speaker,
            "ret": ret,
            "volume": self.default_volume,
        }

    def play_audio_file(self, audio_path: str, app_name: str = "voice_queue") -> dict:
        if self.client is None:
            raise RuntimeError("AudioOutputController is not initialized")

        wav_path, temp_dir = convert_audio_to_robot_wav(Path(audio_path))
        try:
            pcm_list, sample_rate, num_channels, is_ok = read_wav_file(str(wav_path))
            if not is_ok or sample_rate != 16000 or num_channels != 1:
                raise RuntimeError("robot only supports 16kHz mono 16bit PCM WAV")
            duration = len(pcm_list) / float(sample_rate * num_channels * 2)
            ret = play_pcm_stream(self.client, pcm_list, app_name)
            time.sleep(max(duration, 0.5))
            self.client.PlayStop(app_name)
            return {"audio_file": audio_path, "ret": ret, "duration": duration}
        finally:
            if temp_dir:
                shutil.rmtree(temp_dir, ignore_errors=True)


def play_pcm_stream(client, pcm_list, stream_name, chunk_size=32000, sleep_time=0.95):
    pcm_data = bytes(pcm_list)
    stream_id = str(int(time.time() * 1000))
    offset = 0
    total_size = len(pcm_data)

    while offset < total_size:
        remaining = total_size - offset
        current_chunk_size = min(chunk_size, remaining)
        chunk = pcm_data[offset : offset + current_chunk_size]
        ret_code, _ = client.PlayStream(stream_name, stream_id, chunk)
        if ret_code != 0:
            return ret_code
        offset += current_chunk_size
        time.sleep(sleep_time)

    return 0


def convert_audio_to_robot_wav(audio_path: Path):
    suffix = audio_path.suffix.lower()
    if suffix == ".wav":
        return audio_path, None

    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path is None:
        raise RuntimeError("ffmpeg is required for non-wav audio playback")

    temp_dir = tempfile.mkdtemp(prefix="g1_audio_")
    output_wav = Path(temp_dir) / f"{audio_path.stem}_16k_mono.wav"
    cmd = [
        ffmpeg_path,
        "-y",
        "-i",
        str(audio_path),
        "-ar",
        "16000",
        "-ac",
        "1",
        "-sample_fmt",
        "s16",
        str(output_wav),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg convert failed: {result.stderr}")
    return output_wav, temp_dir


def read_wav_file(filename):
    import struct

    with open(filename, "rb") as f:

        def read(fmt):
            return struct.unpack(fmt, f.read(struct.calcsize(fmt)))

        (chunk_id,) = read("<I")
        if chunk_id != 0x46464952:
            return [], -1, -1, False
        read("<I")
        (format_tag,) = read("<I")
        if format_tag != 0x45564157:
            return [], -1, -1, False
        (subchunk1_id,) = read("<I")
        (subchunk1_size,) = read("<I")
        if subchunk1_id == 0x4B4E554A:
            f.seek(subchunk1_size, 1)
            (subchunk1_id,) = read("<I")
            (subchunk1_size,) = read("<I")
        if subchunk1_id != 0x20746D66:
            return [], -1, -1, False
        (audio_format,) = read("<H")
        (num_channels,) = read("<H")
        (sample_rate,) = read("<I")
        read("<I")
        read("<H")
        (bits_per_sample,) = read("<H")
        if audio_format != 1 or bits_per_sample != 16:
            return [], -1, -1, False
        if subchunk1_size == 18:
            read("<H")
        while True:
            subchunk2_id, subchunk2_size = read("<II")
            if subchunk2_id == 0x61746164:
                break
            f.seek(subchunk2_size, 1)
        raw_pcm = f.read(subchunk2_size)
        return list(raw_pcm), sample_rate, num_channels, True
