import json
import unittest
from unittest.mock import patch

from app.services.ai_transport import generate_response
from app.services.provider import provider_status
from requests import Response


class HybridProviderTests(unittest.TestCase):
    def test_provider_configuration(self):
        self.assertFalse(provider_status({"AI_PROVIDER": "hybrid", "GEMINI_API_KEY": "g"})["configured"])
        self.assertTrue(provider_status({"AI_PROVIDER": "hybrid", "GEMINI_API_KEY": "g",
                                         "ANTHROPIC_API_KEY": "c", "CLAUDE_MODEL": "model"})["configured"])
        self.assertTrue(provider_status({"AI_PROVIDER": "claude", "ANTHROPIC_API_KEY": "c",
                                         "CLAUDE_MODEL": "model"})["configured"])

    @patch("app.services.gemini._post_with_retry")
    def test_claude_transport(self, post):
        response = Response()
        response.status_code = 200
        response._content = json.dumps({"content": [{"type": "text", "text": '{"verdict":"Mixed evidence"}'}],
                                        "stop_reason": "end_turn"}).encode()
        post.return_value = response
        body = {"contents": [{"parts": [{"text": "test prompt"}]}]}
        result = generate_response({"AI_PROVIDER": "claude", "ANTHROPIC_API_KEY": "test",
                                    "CLAUDE_MODEL": "model"}, "unused", {}, body, 10)
        self.assertEqual(post.call_args.args[0], "https://api.anthropic.com/v1/messages")
        self.assertEqual(post.call_args.args[1]["x-api-key"], "test")
        self.assertEqual(json.loads(result.json()["candidates"][0]["content"]["parts"][0]["text"])["verdict"], "Mixed evidence")

    @patch("app.services.gemini._post_with_retry")
    def test_gemini_passthrough(self, post):
        generate_response({"AI_PROVIDER": "gemini"}, "gemini-url", {}, {}, 10)
        self.assertEqual(post.call_args.args[0], "gemini-url")


if __name__ == "__main__":
    unittest.main()
