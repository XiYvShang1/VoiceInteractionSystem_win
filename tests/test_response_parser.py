import unittest

from VoiceInteractionSystem_win.src.agent.response_parser import parse_robot_response


class ResponseParserTests(unittest.TestCase):
    def test_parse_flat_payload(self):
        payload = {
            "reply_text": "你好",
            "speech_text": "你好",
            "audio_file": "",
            "actions": [{"type": "arm_action", "name": "high wave"}],
            "auto_release_arm": True,
            "end_session": False,
        }

        parsed = parse_robot_response(payload)

        self.assertEqual(parsed.reply_text, "你好")
        self.assertEqual(parsed.actions[0].name, "high wave")
        self.assertTrue(parsed.execution.auto_release_arm)
