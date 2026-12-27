"""
Agent unit tests

Coverage:
  - validate_sql       : pure logic (no LLM needed)
  - route_classify     : pure logic
  - route_validate     : pure logic
  - route_execute      : pure logic
  - classify_intent    : LLM mock
  - generate_sql       : LLM mock
  - execute_sql        : db.execute_query mock
  - format_response    : LLM mock + db.log_agent mock

Run:
  cd src/Agent && pip install -r requirements-dev.txt
  pytest tests/ -v
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import MagicMock, patch

from agent import (
    AgentState,
    classify_intent,
    generate_sql,
    validate_sql,
    execute_sql,
    format_response,
    handle_error,
    route_classify,
    route_validate,
    route_execute,
)


# ---------- helpers ----------


def base_state(**kwargs) -> AgentState:
    state: AgentState = {
        "question": "先月の受注件数は？",
        "sql": "",
        "result": [],
        "answer": "",
        "error": "",
        "retry_count": 0,
    }
    state.update(kwargs)
    return state


def make_llm_mock(text: str):
    """Mock LLM instance whose invoke() returns text."""
    mock_llm = MagicMock()
    mock_resp = MagicMock()
    mock_resp.content = text
    mock_llm.invoke.return_value = mock_resp
    return mock_llm


# ---------- validate_sql ----------


class TestValidateSql:
    # Guarantee: validate_sql passes SELECT statements, including ones with subqueries, without an error, regardless of letter case.
    def test_valid_select(self):
        result = validate_sql(base_state(sql="SELECT * FROM Orders"))
        assert result["error"] == ""

    # Guarantee: validate_sql passes SELECT statements, including ones with subqueries, without an error, regardless of letter case.
    def test_valid_select_lowercase(self):
        result = validate_sql(base_state(sql="select orderno from orders"))
        assert result["error"] == ""

    # Guarantee: validate_sql treats SQL containing INSERT, UPDATE, DELETE, DROP or TRUNCATE as a whole word as an error and includes the matched keyword in the error message.
    def test_insert_rejected(self):
        result = validate_sql(base_state(sql="INSERT INTO Orders VALUES (1)"))
        assert "INSERT" in result["error"]

    # Guarantee: validate_sql treats SQL containing INSERT, UPDATE, DELETE, DROP or TRUNCATE as a whole word as an error and includes the matched keyword in the error message.
    def test_update_rejected(self):
        result = validate_sql(base_state(sql="UPDATE Orders SET qty = 1"))
        assert "UPDATE" in result["error"]

    # Guarantee: validate_sql treats SQL containing INSERT, UPDATE, DELETE, DROP or TRUNCATE as a whole word as an error and includes the matched keyword in the error message.
    def test_delete_rejected(self):
        result = validate_sql(base_state(sql="DELETE FROM Orders"))
        assert "DELETE" in result["error"]

    # Guarantee: validate_sql treats SQL containing INSERT, UPDATE, DELETE, DROP or TRUNCATE as a whole word as an error and includes the matched keyword in the error message.
    def test_drop_rejected(self):
        result = validate_sql(base_state(sql="DROP TABLE Orders"))
        assert "DROP" in result["error"]

    # Guarantee: validate_sql treats SQL containing INSERT, UPDATE, DELETE, DROP or TRUNCATE as a whole word as an error and includes the matched keyword in the error message.
    def test_truncate_rejected(self):
        result = validate_sql(base_state(sql="TRUNCATE TABLE Orders"))
        assert "TRUNCATE" in result["error"]

    # Guarantee: validate_sql treats SQL that starts with a WITH clause and contains DELETE as an error and includes the matched keyword in the error message.
    def test_non_select_start_rejected(self):
        # Starts with a WITH clause and contains DELETE
        result = validate_sql(
            base_state(sql="WITH cte AS (SELECT 1) DELETE FROM Orders")
        )
        assert result["error"] != ""

    # Guarantee: validate_sql passes SELECT statements, including ones with subqueries, without an error, regardless of letter case.
    def test_select_with_subquery_allowed(self):
        sql = "SELECT * FROM Orders WHERE orderNo IN (SELECT orderNo FROM Orders WHERE qty > 10)"
        result = validate_sql(base_state(sql=sql))
        assert result["error"] == ""


# ---------- routing ----------


class TestRouteClassify:
    # Guarantee: route_classify returns "end" when error is "out_of_scope".
    def test_out_of_scope_goes_to_end(self):
        assert route_classify(base_state(error="out_of_scope")) == "end"

    # Guarantee: route_classify returns "generate_sql" when error is anything other than "out_of_scope", whether an empty string or another string.
    def test_empty_error_goes_to_generate_sql(self):
        assert route_classify(base_state(error="")) == "generate_sql"

    # Guarantee: route_classify returns "generate_sql" when error is anything other than "out_of_scope", whether an empty string or another string.
    def test_other_error_goes_to_generate_sql(self):
        # Errors other than out_of_scope go to generate_sql (the classify stage produces no other error; this is just in case)
        assert route_classify(base_state(error="some_other_error")) == "generate_sql"


class TestRouteValidate:
    # Guarantee: route_validate returns "handle_error" when error is not empty.
    def test_has_error_goes_to_handle_error(self):
        assert route_validate(base_state(error="危険な操作: DELETE")) == "handle_error"

    # Guarantee: route_validate returns "execute_sql" when error is empty.
    def test_no_error_goes_to_execute_sql(self):
        assert route_validate(base_state(error="")) == "execute_sql"


class TestRouteExecute:
    # Guarantee: route_execute returns "format_response" when error is empty.
    def test_success_goes_to_format_response(self):
        assert (
            route_execute(base_state(error="", result=[{"count": 42}]))
            == "format_response"
        )

    # Guarantee: route_execute returns "generate_sql" when there is an error and retry_count < 2.
    def test_first_retry_goes_to_generate_sql(self):
        assert (
            route_execute(base_state(error="column not found", retry_count=1))
            == "generate_sql"
        )

    # Guarantee: route_execute returns "generate_sql" when there is an error and retry_count < 2.
    def test_second_retry_goes_to_generate_sql(self):
        # retry_count=1 < 2 -> can still retry
        assert (
            route_execute(base_state(error="relation not found", retry_count=1))
            == "generate_sql"
        )

    # Guarantee: route_execute returns "handle_error" when there is an error and retry_count >= 2.
    def test_retry_limit_goes_to_handle_error(self):
        # retry_count=2 -> reached the limit
        assert (
            route_execute(base_state(error="column not found", retry_count=2))
            == "handle_error"
        )

    # Guarantee: route_execute returns "format_response" when error is empty.
    def test_no_error_empty_result_goes_to_format_response(self):
        # error="" goes to format_response even with result=[] (the empty response is handled there)
        assert route_execute(base_state(error="", result=[])) == "format_response"


# ---------- classify_intent ----------


class TestClassifyIntent:
    # Guarantee: classify_intent does not set error to "out_of_scope" when the LLM response contains "YES" and does not contain "NO".
    def test_yes_response_passes_through(self):
        with patch("agent._llm", return_value=make_llm_mock("YES")):
            result = classify_intent(base_state(question="先月の受注件数は？"))
        assert result.get("error") != "out_of_scope"

    # Guarantee: classify_intent sets error to "out_of_scope" when the LLM response contains "NO".
    # Guarantee: When the LLM response contains "NO", classify_intent sets answer to a non-empty guidance message, containing "受注", that prompts for questions about order data.
    def test_no_response_sets_out_of_scope(self):
        with patch("agent._llm", return_value=make_llm_mock("NO")):
            result = classify_intent(base_state(question="今日の天気は？"))
        assert result["error"] == "out_of_scope"
        assert result["answer"] != ""

    # Guarantee: When the LLM response contains "NO", classify_intent sets answer to a non-empty guidance message, containing "受注", that prompts for questions about order data.
    def test_out_of_scope_answer_contains_example(self):
        with patch("agent._llm", return_value=make_llm_mock("NO")):
            result = classify_intent(base_state(question="おすすめのランチは？"))
        # Contains guidance for the user
        assert "受注" in result["answer"]


# ---------- generate_sql ----------


class TestGenerateSql:
    # Guarantee: generate_sql generates SQL from the LLM response.
    # Guarantee: generate_sql resets error to an empty string.
    def test_sql_is_generated(self):
        sql_text = "SELECT COUNT(*) FROM Orders WHERE orderdate >= '2026-04-01'"
        with patch("agent._llm", return_value=make_llm_mock(sql_text)):
            result = generate_sql(base_state())
        assert "SELECT" in result["sql"].upper()
        assert result["error"] == ""

    # Guarantee: generate_sql removes code block markers (triple backticks) from the response.
    def test_code_block_backticks_stripped(self):
        with patch(
            "agent._llm",
            return_value=make_llm_mock("```sql\nSELECT * FROM Orders\n```"),
        ):
            result = generate_sql(base_state())
        assert "```" not in result["sql"]

    # Guarantee: generate_sql resets error to an empty string.
    def test_error_cleared_on_new_attempt(self):
        """generate_sql resets error"""
        with patch("agent._llm", return_value=make_llm_mock("SELECT 1")):
            result = generate_sql(base_state(error="前回のエラー", retry_count=1))
        assert result["error"] == ""

    # Guarantee: generate_sql includes the previous error in the prompt when retry_count > 0 and there is a previous error.
    def test_retry_hint_included_in_prompt(self):
        """On retry, the previous error is included in the prompt"""
        mock_llm = make_llm_mock("SELECT * FROM Orders")
        with patch("agent._llm", return_value=mock_llm):
            generate_sql(
                base_state(error='column "hoge" does not exist', retry_count=1)
            )
        messages = mock_llm.invoke.call_args[0][0]
        prompt_text = messages[0].content
        assert 'column "hoge" does not exist' in prompt_text

    # Guarantee: generate_sql does not include a retry hint in the prompt on the first attempt (retry_count == 0).
    def test_no_retry_hint_on_first_attempt(self):
        """No retry hint on the first attempt (retry_count=0)"""
        mock_llm = make_llm_mock("SELECT 1")
        with patch("agent._llm", return_value=mock_llm):
            generate_sql(base_state(retry_count=0))
        messages = mock_llm.invoke.call_args[0][0]
        prompt_text = messages[0].content
        assert "前回のSQLでエラーが発生しました" not in prompt_text


# ---------- execute_sql ----------


class TestExecuteSql:
    # Guarantee: On success, execute_sql returns result as is and sets error to an empty string.
    def test_success_returns_result(self):
        mock_result = [{"count": 42}]
        with patch("agent.db.execute_query", return_value=mock_result):
            result = execute_sql(base_state(sql="SELECT COUNT(*) FROM Orders"))
        assert result["result"] == mock_result
        assert result["error"] == ""

    # Guarantee: When the database access raises an exception, execute_sql includes the exception message in error.
    def test_db_error_sets_error_message(self):
        with patch(
            "agent.db.execute_query",
            side_effect=Exception('relation "orders" does not exist'),
        ):
            result = execute_sql(base_state(sql="SELECT * FROM orders", retry_count=0))
        assert "relation" in result["error"]

    # Guarantee: When the database access raises an exception, execute_sql increases retry_count by 1, so it accumulates over repeated failures.
    def test_db_error_increments_retry_count(self):
        with patch("agent.db.execute_query", side_effect=Exception("syntax error")):
            result = execute_sql(base_state(retry_count=0))
        assert result["retry_count"] == 1

    # Guarantee: When the database access raises an exception, execute_sql increases retry_count by 1, so it accumulates over repeated failures.
    def test_db_error_accumulates_retry_count(self):
        with patch("agent.db.execute_query", side_effect=Exception("syntax error")):
            result = execute_sql(base_state(retry_count=1))
        assert result["retry_count"] == 2


# ---------- format_response ----------


class TestFormatResponse:
    # Guarantee: When result is not empty, format_response sets the LLM response as answer unchanged.
    def test_formats_non_empty_result(self):
        answer_text = "先月の受注件数は42件です。"
        with patch("agent._llm", return_value=make_llm_mock(answer_text)), patch(
            "agent.db.log_agent"
        ):
            result = format_response(
                base_state(
                    sql="SELECT COUNT(*) FROM Orders",
                    result=[{"count": 42}],
                )
            )
        assert result["answer"] == answer_text

    # Guarantee: When result is empty, format_response returns a fixed message containing "見つかりませんでした" without calling the LLM.
    def test_empty_result_returns_not_found(self):
        with patch("agent.db.log_agent"):
            result = format_response(base_state(sql="SELECT * FROM Orders", result=[]))
        assert "見つかりませんでした" in result["answer"]

    # Guarantee: When result is empty, format_response returns a fixed message containing "見つかりませんでした" without calling the LLM.
    def test_empty_result_does_not_call_llm(self):
        """Does not call the LLM when the result is empty"""
        with patch("agent._llm") as mock_llm_factory, patch("agent.db.log_agent"):
            format_response(base_state(result=[]))
        mock_llm_factory.assert_not_called()

    # Guarantee: format_response records one audit log entry through db.log_agent, both on success and on an empty result.
    def test_log_agent_called_on_success(self):
        with patch("agent._llm", return_value=make_llm_mock("42件です。")), patch(
            "agent.db.log_agent"
        ) as mock_log:
            format_response(
                base_state(
                    sql="SELECT COUNT(*) FROM Orders",
                    result=[{"count": 42}],
                )
            )
        mock_log.assert_called_once()

    # Guarantee: format_response records one audit log entry through db.log_agent, both on success and on an empty result.
    def test_log_agent_called_on_empty_result(self):
        with patch("agent.db.log_agent") as mock_log:
            format_response(base_state(result=[]))
        mock_log.assert_called_once()


# ---------- handle_error ----------


class TestHandleError:
    # Guarantee: handle_error sets answer to a message that includes the content of error.
    def test_answer_contains_error_message(self):
        with patch("agent.db.log_agent"):
            result = handle_error(base_state(error='relation "orders" does not exist'))
        assert 'relation "orders" does not exist' in result["answer"]

    # Guarantee: handle_error records an audit log entry through db.log_agent with success=False.
    def test_log_agent_called_with_success_false(self):
        with patch("agent.db.log_agent") as mock_log:
            handle_error(
                base_state(sql="SELECT 1", error="boom", retry_count=2)
            )
        mock_log.assert_called_once_with(
            base_state()["question"], "SELECT 1", False, 2, "boom"
        )
