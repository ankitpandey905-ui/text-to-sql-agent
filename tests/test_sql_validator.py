
import pytest

from app.sql.validator import (
    SQLValidationError,
    validate_and_normalize_sql,
)


def test_accepts_safe_select():
    sql = validate_and_normalize_sql(
        "SELECT id, name FROM public.customers LIMIT 5"
    )
    assert "SELECT" in sql.upper()
    assert "LIMIT 5" in sql.upper()


def test_adds_limit_when_missing():
    sql = validate_and_normalize_sql(
        "SELECT id FROM public.customers"
    )
    assert "LIMIT 100" in sql.upper()


def test_clamps_excessive_limit():
    sql = validate_and_normalize_sql(
        "SELECT id FROM public.orders LIMIT 500"
    )
    assert "LIMIT 100" in sql.upper()


@pytest.mark.parametrize(
    "query",
    [
        "DROP TABLE public.orders",
        "UPDATE public.orders SET status = 'Cancelled'",
        "DELETE FROM public.orders",
        "INSERT INTO public.customers (name, city) VALUES ('X', 'Pune')",
        "SELECT * FROM public.customers; DROP TABLE public.orders",
        "SELECT * FROM private.secrets",
        "SELECT * FROM public.customers -- unsafe comment",
        "SELECT id INTO copied_data FROM public.customers",
        "SELECT pg_sleep(10)",
        "SELECT * FROM public.customers FOR UPDATE",
    ],
)
def test_rejects_unsafe_queries(query):
    with pytest.raises(SQLValidationError):
        validate_and_normalize_sql(query)


def test_rejects_empty_query():
    with pytest.raises(SQLValidationError):
        validate_and_normalize_sql("")


def test_rejects_markdown_fences():
    with pytest.raises(SQLValidationError):
        validate_and_normalize_sql(
            "```sql\nSELECT id FROM public.customers\n```"
        )
