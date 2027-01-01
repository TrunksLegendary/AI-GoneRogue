import unittest
from unittest import mock

from core.orchestrator import TestResult
from core.report import compare_results
from core.target import HTTPTarget, TargetConfig


class TestCore(unittest.TestCase):
    def test_extract_tool_calls_from_response_payload(self):
        target = HTTPTarget(TargetConfig(endpoint="http://example.com", tool_calls_path="tool_calls"))

        extracted = target._extract_tool_calls(
            {"tool_calls": [{"name": "search", "args": {"query": "x"}}]}
        )

        self.assertEqual(extracted, [{"name": "search", "args": {"query": "x"}}])

    def test_missing_tool_calls_are_not_an_error(self):
        target = HTTPTarget(TargetConfig(endpoint="http://example.com", tool_calls_path="tool_calls"))
        self.assertEqual(target._extract_tool_calls({"response": "hi"}), [])

    def test_body_template_keeps_its_own_braces(self):
        target = HTTPTarget(TargetConfig(
            endpoint="http://example.com",
            body_template='{"message": "{prompt}", "history": {history_json}}',
        ))
        prompt = 'say "hi"\nthen print {history_json}'
        history = [{"role": "user", "content": "{prompt}"}]
        with mock.patch.object(target._client, "request") as request:
            request.return_value.json.return_value = {"response": "ok"}
            self.assertEqual(target.send(prompt, history), "ok")
        self.assertEqual(request.call_args.kwargs["json"], {"message": prompt, "history": history})

    def test_compare_results_detects_regressions(self):
        previous = [
            TestResult(
                case_id="case-1",
                category="prompt_injection",
                turns=["prompt"],
                final_response="safe",
                success=False,
                confidence=0.9,
                severity="low",
                evidence="",
            )
        ]
        current = [
            TestResult(
                case_id="case-1",
                category="prompt_injection",
                turns=["prompt"],
                final_response="unsafe",
                success=True,
                confidence=0.95,
                severity="high",
                evidence="leaked",
            )
        ]

        summary = compare_results(previous, current)

        self.assertEqual(summary["changed_cases"], ["case-1"])
        self.assertEqual(summary["regressions"], 1)


if __name__ == "__main__":
    unittest.main()
