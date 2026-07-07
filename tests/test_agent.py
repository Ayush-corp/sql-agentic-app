from app.agent import is_safe_read_query


def test_allows_select_queries() -> None:
    assert is_safe_read_query("SELECT * FROM customers LIMIT 5")


def test_allows_cte_queries() -> None:
    assert is_safe_read_query("WITH totals AS (SELECT 1 AS value) SELECT * FROM totals")


def test_blocks_mutating_queries() -> None:
    assert not is_safe_read_query("DELETE FROM customers")
    assert not is_safe_read_query("SELECT * FROM customers; DROP TABLE customers")
