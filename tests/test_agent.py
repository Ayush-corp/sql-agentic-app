from unittest.mock import patch

from botocore.exceptions import ClientError

from app.agent.app import handler
from app.agent.sql_agent import answer_question, is_safe_read_query
from app.shared.models import AskResponse
from app.shared.models import AskRequest


def test_allows_select_queries() -> None:
    assert is_safe_read_query("SELECT * FROM customers LIMIT 5")


def test_allows_cte_queries() -> None:
    assert is_safe_read_query("WITH totals AS (SELECT 1 AS value) SELECT * FROM totals")


def test_blocks_mutating_queries() -> None:
    assert not is_safe_read_query("DELETE FROM customers")
    assert not is_safe_read_query("SELECT * FROM customers; DROP TABLE customers")


def test_answer_question_uses_bedrock_sql() -> None:
    class FakeBedrockClient:
        def converse(self, **kwargs):
            return {
                "output": {
                    "message": {
                        "content": [
                            {
                                "text": (
                                    '{"sql":"SELECT COUNT(*) AS row_count FROM customers",'
                                    '"reasoning":"Count customers.",'
                                    '"confidence":"high"}'
                                )
                            }
                        ]
                    }
                }
            }

    with patch("app.agent.sql_agent.boto3.client", return_value=FakeBedrockClient()):
        response = answer_question(AskRequest(question="count customers", execute=False))

    assert response.source == "bedrock"
    assert response.sql == "SELECT COUNT(*) AS row_count FROM customers"
    assert response.result is None


def test_answer_question_uses_safe_fallback_when_bedrock_quota_is_exhausted() -> None:
    class ThrottledBedrockClient:
        def converse(self, **kwargs):
            raise ClientError(
                {
                    "Error": {
                        "Code": "ThrottlingException",
                        "Message": "Too many tokens per day, please wait before trying again.",
                    }
                },
                "Converse",
            )

    with patch("app.agent.sql_agent.boto3.client", return_value=ThrottledBedrockClient()):
        response = answer_question(
            AskRequest(
                question="List the top 5 customers by total order amount.",
                execute=False,
            )
        )

    assert response.source == "fallback"
    assert is_safe_read_query(response.sql)
    assert "customers" in response.sql
    assert "order_items" in response.sql
    assert response.result is None


def test_handler_accepts_agentcore_prompt_envelope() -> None:
    fake_response = AskResponse(
        sql="SELECT COUNT(*) AS row_count FROM customers",
        reasoning="Count customers.",
        confidence="high",
        source="test",
        result=None,
    )

    with patch("app.agent.app.answer_question", return_value=fake_response) as mock_answer:
        response = handler(
            {
                "prompt": (
                    '{"question":"How many customers are there?",'
                    '"execute":false}'
                )
            }
        )

    assert response["sql"] == "SELECT COUNT(*) AS row_count FROM customers"
    mock_answer.assert_called_once()
    assert mock_answer.call_args.args[0].question == "How many customers are there?"
    assert mock_answer.call_args.args[0].execute is False
