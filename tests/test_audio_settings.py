import tempfile
import unittest
from pathlib import Path

from VoiceInteractionSystem_win.src.runtime.audio_settings import (
    read_audio_settings,
    write_audio_settings,
)


class AudioSettingsTests(unittest.TestCase):
    def test_write_and_read_audio_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_audio_settings(root, {"volume": 66})
            settings = read_audio_settings(root)
            self.assertEqual(settings["volume"], 66)
