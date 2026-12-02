import json
import unittest
from unittest.mock import patch

import httpx
from fastapi import HTTPException
from langchain_groq import ChatGroq

from app.rag.llm import rank_incidents


class GroqContractTest(unittest.TestCase):
    def invoke(self, handler):
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch("app.rag.llm.ChatGroq", side_effect=lambda **options: ChatGroq(http_client=client, **options)):
                return rank_incidents("openai/gpt-oss-20b", "test-only", '{"report":{}}')

    def test_structured_request_and_response(self):
        def handle(request):
            self.assertEqual(str(request.url), "https://api.groq.com/openai/v1/chat/completions")
            data = json.loads(request.content)
            self.assertEqual(data["model"], "openai/gpt-oss-20b")
            self.assertEqual(data.get("temperature"), 0)
            self.assertEqual(data["response_format"]["type"], "json_schema")
            self.assertTrue(data["response_format"]["json_schema"]["strict"])
            self.assertEqual(data["messages"][0]["role"], "system")
            return self.completion('{"matches":[{"incident_id":5,"relevance":"high",'
                                   '"match_type":"related_incident","reason":"Same type of outage."}]}')

        self.assertEqual(self.invoke(handle).matches[0].incident_id, 5)

    @staticmethod
    def completion(content):
        return httpx.Response(200, json={
            "id": "test-completion", "object": "chat.completion", "created": 1, "model": "openai/gpt-oss-20b",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
        })

    def test_invalid_output(self):
        with self.assertRaises(HTTPException) as failure:
            self.invoke(lambda request: self.completion('{"matches":[{"incident_id":5}]}'))
        self.assertEqual(failure.exception.status_code, 502)

    def test_provider_errors(self):
        cases = ((429, 429), (503, 502))
        for provider_status, app_status in cases:
            with self.subTest(provider_status=provider_status), self.assertRaises(HTTPException) as failure:
                self.invoke(lambda request: httpx.Response(provider_status, headers={"Retry-After": "12"},
                                                           json={"error": {"message": "Provider error"}}))
            self.assertEqual(failure.exception.status_code, app_status)
            if provider_status == 429:
                self.assertEqual(failure.exception.headers["Retry-After"], "12")

        def timed_out(request):
            raise httpx.ReadTimeout("Test timeout", request=request)

        with self.assertRaises(HTTPException) as failure:
            self.invoke(timed_out)
        self.assertEqual(failure.exception.status_code, 504)
