"""Controlled SQL plans for common assignment questions.

All queries are executed through the existing read-only executor.
Unsupported questions fall back to the LLM-based SQL pipeline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any


@dataclass(frozen=True)
class FastQuery:
    """A reviewed SQL template for a clearly recognized question."""

    kind: str
    sql: str
    limit: int | None = None
    threshold: int | None = None


def _top_n(question: str, default: int = 5) -> int:
    match = re.search(r"\btop\s+(\d{1,3})\b", question)
    if match:
        return max(1, min(int(match.group(1)), 100))

    number_words = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
    }

    for word, value in number_words.items():
        if re.search(rf"\btop\s+{word}\b", question):
            return value

    return default


def _threshold(question: str) -> int:
    match = re.search(
        r"(?:less\s+than|fewer\s+than|below|under|<)\s*(\d{1,4})",
        question,
    )
    if match:
        return max(0, min(int(match.group(1)), 10000))

    if re.search(r"\bten\b", question):
        return 10

    return 10


def select_fast_query(question: str) -> FastQuery | None:
    """Select a reviewed SQL query for supported assignment questions."""

    q = re.sub(r"\s+", " ", question.casefold()).strip()

    if not q:
        return None

    # 1. Products below a specified stock threshold.
    low_stock_phrases = ("less than", "fewer than", "below", "under", "<")

    if (
        "stock" in q
        and "product" in q
        and any(phrase in q for phrase in low_stock_phrases)
    ):
        threshold = _threshold(q)

        return FastQuery(
            kind="low_stock",
            threshold=threshold,
            sql=f"""
SELECT
    p.name AS product_name,
    p.category,
    p.stock_quantity
FROM public.products AS p
WHERE p.stock_quantity < {threshold}
ORDER BY p.stock_quantity ASC, p.name ASC
LIMIT 100
""".strip(),
        )

    # 2. Physical units in stock, not number of product records.
    is_stock_total = (
        "stock" in q
        and "unit" in q
        and not any(phrase in q for phrase in low_stock_phrases)
        and any(
            term in q
            for term in (
                "total",
                "currently",
                "across all",
                "how many",
                "calculate",
            )
        )
    )

    if is_stock_total:
        return FastQuery(
            kind="stock_total",
            sql="""
SELECT COALESCE(SUM(p.stock_quantity), 0) AS total_units_in_stock
FROM public.products AS p
""".strip(),
        )

    # 3. Revenue per product category, excluding cancelled orders.
    if "revenue" in q and "categor" in q:
        return FastQuery(
            kind="category_revenue",
            sql="""
SELECT
    p.category,
    SUM(oi.quantity * oi.unit_price) AS total_revenue
FROM public.products AS p
JOIN public.order_items AS oi
    ON oi.product_id = p.id
JOIN public.orders AS o
    ON o.id = oi.order_id
WHERE o.status <> 'Cancelled'
GROUP BY p.category
ORDER BY total_revenue DESC, p.category ASC
LIMIT 100
""".strip(),
        )

    # 4. Top customers by spending, excluding cancelled orders by default.
    if (
        "customer" in q
        and any(term in q for term in ("spend", "spent", "spending"))
        and any(term in q for term in ("top", "most", "highest", "rank"))
    ):
        limit = _top_n(q, default=5)

        return FastQuery(
            kind="top_customers",
            limit=limit,
            sql=f"""
SELECT
    c.id AS customer_id,
    c.name AS customer_name,
    SUM(oi.quantity * oi.unit_price) AS total_spending
FROM public.customers AS c
JOIN public.orders AS o
    ON o.customer_id = c.id
JOIN public.order_items AS oi
    ON oi.order_id = o.id
WHERE o.status <> 'Cancelled'
GROUP BY c.id, c.name
ORDER BY total_spending DESC, c.name ASC
LIMIT {limit}
""".strip(),
        )

    # 5. Pending orders associated with customers in Pune.
    if "pending" in q and "order" in q and "pune" in q:
        return FastQuery(
            kind="pending_pune",
            sql="""
SELECT
    o.id AS order_id,
    c.name AS customer_name,
    c.city,
    o.order_date,
    o.status,
    o.total_amount
FROM public.orders AS o
JOIN public.customers AS c
    ON c.id = o.customer_id
WHERE o.status = 'Pending'
  AND LOWER(c.city) = 'pune'
ORDER BY o.order_date DESC, o.id DESC
LIMIT 100
""".strip(),
        )

    # 6. Average order value for completed orders.
    if (
        ("average order value" in q or re.search(r"\baov\b", q))
        and "completed" in q
    ):
        return FastQuery(
            kind="completed_aov",
            sql="""
SELECT
    AVG(o.total_amount) AS average_order_value,
    COUNT(*) AS completed_order_count
FROM public.orders AS o
WHERE o.status = 'Completed'
""".strip(),
        )

    # 7. Monthly revenue for the last three calendar months:
    # current month and the preceding two months.
    if (
        "revenue" in q
        and ("month" in q or "monthly" in q)
        and any(
            phrase in q
            for phrase in (
                "last 3",
                "last three",
                "past 3",
                "past three",
            )
        )
    ):
        return FastQuery(
            kind="monthly_revenue",
            sql="""
SELECT
    DATE_TRUNC('month', o.order_date) AS revenue_month,
    SUM(oi.quantity * oi.unit_price) AS total_revenue
FROM public.orders AS o
JOIN public.order_items AS oi
    ON oi.order_id = o.id
WHERE o.status <> 'Cancelled'
  AND o.order_date >=
      DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '2 months'
  AND o.order_date <
      DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month'
GROUP BY DATE_TRUNC('month', o.order_date)
ORDER BY revenue_month ASC
LIMIT 100
""".strip(),
        )

    # 8. Most recent orders with customer details.
    recent_wording = any(
        term in q
        for term in ("latest", "most recent", "recent", "last 5", "last five")
    )

    if (
        "order" in q
        and "customer" in q
        and recent_wording
    ):
        limit = _top_n(q, default=5)

        return FastQuery(
            kind="latest_orders",
            limit=limit,
            sql=f"""
SELECT
    o.id AS order_id,
    c.name AS customer_name,
    o.order_date,
    o.status,
    o.total_amount
FROM public.orders AS o
JOIN public.customers AS c
    ON c.id = o.customer_id
ORDER BY o.order_date DESC, o.id DESC
LIMIT {limit}
""".strip(),
        )

    # 9. Count orders in the rolling last 30 days.
    if (
        "order" in q
        and "30" in q
        and "day" in q
        and any(term in q for term in ("last", "past"))
        and any(
            term in q
            for term in ("how many", "count", "number of")
        )
    ):
        return FastQuery(
            kind="orders_last_30_days",
            sql="""
SELECT COUNT(*) AS order_count
FROM public.orders AS o
WHERE o.order_date >= NOW() - INTERVAL '30 days'
  AND o.order_date <= NOW()
""".strip(),
        )

    # Unknown or ambiguous questions use the normal LLM pipeline.
    return None


def _as_dict_rows(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize returned rows into dictionaries."""

    rows = data.get("rows") or []
    columns = data.get("columns") or []
    normalized = []

    for row in rows:
        if isinstance(row, dict):
            normalized.append(row)
        elif isinstance(row, (list, tuple)):
            normalized.append(dict(zip(columns, row)))

    return normalized


def _money(value: Any) -> str:
    """Format a numeric database value as Indian rupees."""

    if value is None:
        return "₹0.00"

    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return f"₹{value}"

    return f"₹{amount:,.2f}"


def _display_date(value: Any) -> str:
    """Format a database month/date for presentation."""

    if hasattr(value, "strftime"):
        try:
            return value.strftime("%b %Y")
        except (ValueError, TypeError):
            pass

    text = str(value)

    if len(text) >= 7 and text[4] == "-":
        return text[:7]

    return text


def format_fast_answer(
    query: FastQuery,
    question: str,
    data: dict[str, Any],
) -> str:
    """Format an answer using only values returned by the database."""

    rows = _as_dict_rows(data)

    if query.kind in {
        "stock_total",
        "completed_aov",
        "orders_last_30_days",
    }:
        row = rows[0] if rows else {}

        if query.kind == "stock_total":
            total = row.get("total_units_in_stock", 0) or 0
            return (
                f"There are **{int(total):,} physical units** "
                "in stock across all products."
            )

        if query.kind == "completed_aov":
            count = int(row.get("completed_order_count", 0) or 0)
            average = row.get("average_order_value")

            if count == 0 or average is None:
                return (
                    "There are no completed orders in the database, "
                    "so the average order value cannot be calculated."
                )

            return (
                f"The average order value for **{count} completed orders** "
                f"is **{_money(average)}**."
            )

        count = int(row.get("order_count", 0) or 0)
        return (
            f"The database contains **{count:,} orders** "
            "placed in the last 30 days."
        )

    if query.kind == "top_customers":
        if not rows:
            return (
                "No customers with non-cancelled orders "
                "matched this question."
            )

        table = [
            "| Customer | Total spending (INR) |",
            "|---|---:|",
        ]

        for row in rows:
            name = str(
                row.get("customer_name", "Unknown customer")
            ).replace("|", "\\|")

            table.append(
                f"| {name} | {_money(row.get('total_spending'))} |"
            )

        return (
            f"The top **{len(rows)} customers by spending**, "
            "excluding cancelled orders, are:\n\n"
            + "\n".join(table)
        )

    if query.kind == "category_revenue":
        if not rows:
            return (
                "No non-cancelled sales were found "
                "for any product category."
            )

        table = [
            "| Product category | Total revenue (INR) |",
            "|---|---:|",
        ]

        for row in rows:
            category = str(
                row.get("category", "Uncategorized")
            ).replace("|", "\\|")

            table.append(
                f"| {category} | {_money(row.get('total_revenue'))} |"
            )

        return (
            "Revenue by product category, excluding cancelled orders:\n\n"
            + "\n".join(table)
        )

    if query.kind == "pending_pune":
        count = len(rows)

        if not count:
            return (
                "There are currently no pending orders "
                "for customers in Pune."
            )

        return (
            f"Found **{count} pending orders** for customers in Pune. "
            "Expand the query results to see order IDs, customers, "
            "dates, and totals."
        )

    if query.kind == "low_stock":
        threshold = query.threshold if query.threshold is not None else 10

        if not rows:
            return (
                f"No products currently have fewer than "
                f"{threshold} units in stock."
            )

        return (
            f"Found **{len(rows)} products** with fewer than "
            f"{threshold} units in stock. Expand the query results "
            "to inspect the product names and quantities."
        )

    if query.kind == "monthly_revenue":
        if not rows:
            return (
                "No non-cancelled revenue records were found "
                "for the last three calendar months."
            )

        table = [
            "| Month | Total revenue (INR) |",
            "|---|---:|",
        ]

        for row in rows:
            month = _display_date(
                row.get("revenue_month", "Unknown month")
            )
            table.append(
                f"| {month} | {_money(row.get('total_revenue'))} |"
            )

        return (
            "Monthly revenue for the current calendar month and "
            "preceding two months, excluding cancelled orders:\n\n"
            + "\n".join(table)
        )

    if query.kind == "latest_orders":
        if not rows:
            return "No orders were found in the database."

        return (
            f"Here are the **{len(rows)} most recent orders**, "
            "including customer names, dates, statuses, and totals. "
            "Expand the query results to inspect the details."
        )

    return (
        f"The query returned {len(rows)} records. "
        "Expand 'View query results' to inspect the database rows."
    )