"""ASGI integration tests for the FastAPI forecast adapter."""

import asyncio
import json
import unittest

from grade_forecast.api import app


def _call_forecast(payload: bytes):
    async def run():
        async with app.router.lifespan_context(app):
            scope = {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "POST",
                "path": "/v1/forecast",
                "raw_path": b"/v1/forecast",
                "query_string": b"",
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode("ascii")),
                ],
                "client": ("127.0.0.1", 0),
                "server": ("127.0.0.1", 8760),
                "scheme": "http",
                "app": app,
            }
            sent = False
            messages = []

            async def receive():
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": payload, "more_body": False}
                return {"type": "http.disconnect"}

            async def send(message):
                messages.append(message)

            await app(scope, receive, send)
            start = next(m for m in messages if m["type"] == "http.response.start")
            body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
            return start["status"], json.loads(body)

    return asyncio.run(run())


class ApiTests(unittest.TestCase):
    def test_optional_context_and_bounds(self):
        status, body = _call_forecast(b'{"r1":75,"other_r1":85}')
        self.assertEqual(status, 200)
        self.assertTrue(body["context_used"])
        self.assertEqual(len(body["interval"]), 2)
        self.assertFalse(body["review_flag"])
        self.assertAlmostEqual(body["final_grade"], 78.35, places=2)
        for payload in (b'{"r1":75,"other_r1":101}', b'{"r1":75,"stress":true}'):
            self.assertEqual(_call_forecast(payload)[0], 422)

    def test_early_late_and_history_forecasts(self):
        status, body = _call_forecast(b'{"r1": 75}')
        self.assertEqual(status, 200)
        self.assertEqual(body["stage"], "early")
        self.assertEqual(body["status"], "estimated")
        self.assertIsNone(body["exam_score"])
        self.assertFalse(body["history_used"])
        self.assertEqual(len(body["model_revision"]), 64)

        status, body = _call_forecast(b'{"r1": 75, "r2": 85, "prior_average": 78.2}')
        self.assertEqual(status, 200)
        self.assertEqual(body["stage"], "late")
        self.assertEqual(body["status"], "estimated")
        self.assertTrue(body["history_used"])
        self.assertIsNotNone(body["exam_score"])
        self.assertIsNotNone(body["final_grade"])

    def test_rating_below_50_and_validation_errors(self):
        status, body = _call_forecast(b'{"r1": 40, "r2": 50}')
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "rating_below_50")
        self.assertIsNone(body["final_grade"])

        for bad in (b'{"r1": true}', b'{"r1": 101}', b'{"r1": 70, "extra": 1}'):
            with self.subTest(bad=bad):
                status, _ = _call_forecast(bad)
                self.assertEqual(status, 422)


if __name__ == "__main__":
    unittest.main()
