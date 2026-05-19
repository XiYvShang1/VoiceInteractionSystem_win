import unittest

from VoiceInteractionSystem_win.src.agent.response_parser import parse_robot_response
from VoiceInteractionSystem_win.src.orchestrator.executor import execute_response


class ExecutorTests(unittest.TestCase):
    def test_fixed_combo_uses_audio_and_action_shape(self):
        response = parse_robot_response(
            {
                "reply_text": "劳大来了",
                "speech_text": "不会播报这句",
                "audio_file": "demo.wav",
                "actions": [{"type": "arm_action", "name": "two-hand kiss"}],
                "auto_release_arm": True,
                "end_session": False,
            }
        )

        result = execute_response(
            response, dry_run=True, runtime_state={"safe_for_arm_actions": True}
        )

        self.assertEqual(result["kind"], "fixed_combo")
        self.assertEqual(result["audio"]["audio_file"], "demo.wav")
        self.assertEqual(result["actions"][0]["name"], "two-hand kiss")
