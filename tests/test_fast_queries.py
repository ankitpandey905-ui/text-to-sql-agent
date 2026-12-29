from app.sql.fast_queries import (
    format_fast_answer,
    select_fast_query,
)


def test_total_stock_uses_sum_not_product_count():
    query = select_fast_query(
        "Calculate the total number of units currently in stock."
    )

    assert query is not None
    assert query.kind == "stock_total"
    assert "SUM(p.stock_quantity)" in query.sql
    assert "COUNT(" not in query.sql.upper()


def test_top_customers_excludes_cancelled_orders_and_uses_item_values():
    query = select_fast_query(
        "Show the top 5 customers who have spent the most money."
    )

    assert query is not None
    assert query.kind == "top_customers"
    assert "o.status <> 'Cancelled'" in query.sql
    assert "SUM(oi.quantity * oi.unit_price)" in query.sql
    assert "LIMIT 5" in query.sql


def test_category_revenue_joins_orders_and_excludes_cancelled():
    query = select_fast_query("Show revenue by product category.")

    assert query is not None
    assert query.kind == "category_revenue"
    assert "JOIN public.orders" in query.sql
    assert "o.status <> 'Cancelled'" in query.sql
    assert "GROUP BY p.category" in query.sql


def test_pending_orders_from_pune():
    query = select_fast_query("Show pending orders from Pune.")

    assert query is not None
    assert query.kind == "pending_pune"
    assert "o.status = 'Pending'" in query.sql
    assert "LOWER(c.city) = 'pune'" in query.sql


def test_low_stock_products():
    query = select_fast_query(
        "Which products have less than 10 units in stock?"
    )

    assert query is not None
    assert query.kind == "low_stock"
    assert "p.stock_quantity < 10" in query.sql


def test_completed_order_average_order_value():
    query = select_fast_query(
        "What is the average order value for completed orders?"
    )

    assert query is not None
    assert query.kind == "completed_aov"
    assert "AVG(o.total_amount)" in query.sql
    assert "o.status = 'Completed'" in query.sql


def test_monthly_revenue_has_date_and_cancelled_filters():
    query = select_fast_query(
        "Compare monthly revenue for the last 3 months."
    )

    assert query is not None
    assert query.kind == "monthly_revenue"
    assert "DATE_TRUNC('month'" in query.sql
    assert "o.status <> 'Cancelled'" in query.sql


def test_out_of_scope_question_does_not_match_fast_query():
    assert select_fast_query("What is the weather in Pune?") is None


def test_fast_answer_uses_database_values():
    question = "Calculate the total number of units currently in stock."
    query = select_fast_query(question)

    assert query is not None

    answer = format_fast_answer(
        query,
        question,
        {
            "columns": ["total_units_in_stock"],
            "rows": [{"total_units_in_stock": 280}],
            "row_count": 1,
        },
    )

    assert "280 physical units" in answer