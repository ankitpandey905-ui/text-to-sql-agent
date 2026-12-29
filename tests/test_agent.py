
import pytest

import app.agent_runner as runner
from app.agent import classify_question, parse_intent_response
from app.sql.validator import SQLValidationError


class FakeLLM:
    """Deterministic mock LLM for tests; no Ollama/API call is made."""

    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = []

    def generate(self, messages):
        self.calls.append(messages)
        if not self.responses:
            raise AssertionError("Unexpected LLM call in test")
        return self.responses.pop(0)


def test_parse_valid_intent():
    result = parse_intent_response(
        '{"decision":"answerable","message":""}'
    )
    assert result == {"decision": "answerable", "message": ""}


def test_parse_invalid_intent_is_rejected():
    with pytest.raises(ValueError):
        parse_intent_response(
            '{"decision":"delete_database","message":""}'
        )


def test_empty_question_requests_clarification():
    llm = FakeLLM()
    result = classify_question(llm, "  ")

    assert result["decision"] == "clarification"
    assert len(llm.calls) == 0


def test_ambiguous_question_requests_clarification():
    llm = FakeLLM()
    result = classify_question(llm, "Show me the best customers")

    assert result["decision"] == "clarification"
    assert len(llm.calls) == 0


def test_answerable_database_question_skips_llm():
    llm = FakeLLM()

    result = classify_question(
        llm, "Show the top 5 customers by spending"
    )

    assert result["decision"] == "answerable"
    assert result["message"] == ""
    assert len(llm.calls) == 0


def test_out_of_scope_question():
    llm = FakeLLM([
        '{"decision":"out_of_scope",'
        '"message":"Weather data is unavailable."}'
    ])

    result = classify_question(
        llm, "What will the weather be tomorrow?"
    )

    assert result["decision"] == "out_of_scope"
    assert "Weather" in result["message"]


def test_agent_returns_empty_question_message():
    llm = FakeLLM()
    result = runner.answer_question(llm, "   ")

    assert result["status"] == "clarification"
    assert result["sql"] is None
    assert len(llm.calls) == 0


def test_out_of_scope_question_does_not_execute_sql(monkeypatch):
    llm = FakeLLM()

    monkeypatch.setattr(
        runner,
        "classify_question",
        lambda llm, question: {
            "decision": "out_of_scope",
            "message": "This database does not contain weather data.",
        },
    )

    def should_not_execute(sql):
        raise AssertionError("SQL must not execute for out-of-scope input")

    monkeypatch.setattr(
        runner, "execute_readonly_query", should_not_execute
    )

    result = runner.answer_question(
        llm, "What will the weather be tomorrow?"
    )

    assert result["status"] == "out_of_scope"
    assert result["sql"] is None


def test_validation_error_retries_once(monkeypatch):
    llm = FakeLLM([
        "SELECT unsafe_query",
        "SELECT id FROM public.customers LIMIT 1",
    ])

    monkeypatch.setattr(
        runner,
        "classify_question",
        lambda llm, question: {
            "decision": "answerable",
            "message": "",
        },
    )
    monkeypatch.setattr(
        runner,
        "build_sql_messages",
        lambda question: [
            {"role": "system", "content": "Test prompt"},
            {"role": "user", "content": question},
        ],
    )

    execution_count = 0

    def mock_execute(sql):
        nonlocal execution_count
        execution_count += 1

        if execution_count == 1:
            raise SQLValidationError("Synthetic validation failure")

        return {
            "columns": ["id"],
            "rows": [{"id": 1}],
            "row_count": 1,
        }

    monkeypatch.setattr(
        runner, "execute_readonly_query", mock_execute
    )
    monkeypatch.setattr(
        runner,
        "_summarize_results",
        lambda llm, question, data: "Found one matching customer.",
    )

    result = runner.answer_question(
        llm, "Show one customer"
    )

    assert result["status"] == "success"
    assert execution_count == 2
    assert result["data"]["row_count"] == 1
    assert len(llm.calls) == 2


def test_validation_retry_is_limited_to_once(monkeypatch):
    llm = FakeLLM([
        "SELECT invalid_one",
        "SELECT invalid_two",
    ])

    monkeypatch.setattr(
        runner,
        "classify_question",
        lambda llm, question: {
            "decision": "answerable",
            "message": "",
        },
    )
    monkeypatch.setattr(
        runner,
        "build_sql_messages",
        lambda question: [
            {"role": "system", "content": "Test prompt"},
            {"role": "user", "content": question},
        ],
    )

    execution_count = 0

    def always_reject(sql):
        nonlocal execution_count
        execution_count += 1
        raise SQLValidationError("Synthetic validation failure")

    monkeypatch.setattr(
        runner, "execute_readonly_query", always_reject
    )

    result = runner.answer_question(llm, "Show a customer")

    assert result["status"] == "error"
    assert execution_count == 2
    assert len(llm.calls) == 2
