"""
Unit tests for the FastAPI endpoints (main.py)

Coverage:
  - GET /health : pure logic
  - POST /chat  : mocks agent_graph.invoke and verifies request validation and response shaping

Run:
  cd src/Agent && pip install -r requirements-dev.txt
  pytest tests/ -v
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


# ---------- GET /health ----------
class TestHealth:
    # Guarantee: GET /health returns 200 with {"status": "ok"}.
    def test_health_returns_ok(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


# ---------- POST /chat ----------
class TestChat:
    def _final_state(self, **overrides):
        state = {
            "question": "受注件数は？",
            "sql": "SELECT COUNT(*) FROM orders",
            "result": [{"count": 3}],
            "answer": "受注は3件です。",
            "error": "",
            "retry_count": 0,
        }
        state.update(overrides)
        return state

    # Guarantee: POST /chat builds answer, sql and data from the final state and returns them with 200.
    @patch("main.agent_graph")
    def test_chat_returns_answer_sql_and_data(self, mock_graph):
        mock_graph.invoke.return_value = self._final_state()

        response = client.post("/chat", json={"message": "受注件数は？"})

        assert response.status_code == 200
        body = response.json()
        assert body["answer"] == "受注は3件です。"
        assert body["sql"] == "SELECT COUNT(*) FROM orders"
        assert body["data"] == [{"count": 3}]

    # Guarantee: POST /chat passes message to agent_graph.invoke as the question of the initial state (retry_count=0, error="").
    @patch("main.agent_graph")
    def test_chat_passes_message_as_initial_question(self, mock_graph):
        mock_graph.invoke.return_value = self._final_state()

        client.post("/chat", json={"message": "先月の売上は？"})

        initial = mock_graph.invoke.call_args.args[0]
        assert initial["question"] == "先月の売上は？"
        assert initial["retry_count"] == 0
        assert initial["error"] == ""

    # Guarantee: POST /chat sets sql in the response to null when sql in the final state is an empty string.
    @patch("main.agent_graph")
    def test_chat_empty_sql_becomes_null(self, mock_graph):
        # When no SQL was generated, as with out_of_scope, sql is returned as null
        mock_graph.invoke.return_value = self._final_state(sql="", result=[])

        response = client.post("/chat", json={"message": "こんにちは"})

        assert response.status_code == 200
        body = response.json()
        assert body["sql"] is None
        assert body["data"] == []

    # Guarantee: POST /chat returns 422 when message is missing.
    def test_chat_missing_message_returns_422(self):
        response = client.post("/chat", json={})
        assert response.status_code == 422
