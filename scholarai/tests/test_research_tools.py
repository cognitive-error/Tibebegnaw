import unittest
from unittest.mock import patch, Mock
from app.services.research_tools import generate_tool, FIELDS
from app.services.errors import IntegrationError

class ResearchToolsTest(unittest.TestCase):
    def setUp(self):
        self.report = {"research_idea": "A medical research question", "papers_analyzed": 1,
                       "references": [{"title": "Example paper"}], "knowledge_graph": {"nodes": []}}
        self.config = {"AI_PROVIDER": "claude", "ANTHROPIC_API_KEY": "test"}

    def test_reject_missing_evidence(self):
        with self.assertRaises(IntegrationError) as caught:
            generate_tool("hypotheses", {"research_idea": "Question"}, self.config)
        self.assertEqual(caught.exception.status_code, 422)

    def test_invalid_action(self):
        with self.assertRaises(IntegrationError):
            generate_tool("unknown", self.report, self.config)

    @patch("app.services.research_tools.generate_response")
    def test_all_actions_and_reference_filter(self, transport):
        import json
        for action, fields in FIELDS.items():
            payload = {k: "Draft" for k in fields}
            payload["reference_titles"] = ["Example paper", "Invented paper"]
            response = Mock(ok=True)
            response.json.return_value = {"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]}
            transport.return_value = response
            result = generate_tool(action, self.report, self.config)
            self.assertEqual(set(result["sections"]), set(fields))
            self.assertEqual(result["references"], self.report["references"])

    @patch("app.services.research_tools.generate_response")
    def test_incomplete_output(self, transport):
        response = Mock(ok=True)
        response.json.return_value = {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}
        transport.return_value = response
        with self.assertRaises(IntegrationError) as caught:
            generate_tool("hypotheses", self.report, self.config)
        self.assertEqual(caught.exception.status_code, 502)
