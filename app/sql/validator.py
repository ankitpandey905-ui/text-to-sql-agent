
import re

import sqlglot
from sqlglot import exp


ALLOWED_TABLES = {
    "customers",
    "products",
    "orders",
    "order_items",
}

BLOCKED_FUNCTIONS = {
    "pg_sleep",
    "pg_read_file",
    "pg_read_binary_file",
    "pg_ls_dir",
    "pg_stat_file",
    "lo_import",
    "lo_export",
    "dblink",
    "set_config",
    "setval",
    "nextval",
    "pg_notify",
    "pg_terminate_backend",
    "pg_cancel_backend",
    "pg_advisory_lock",
    "pg_advisory_xact_lock",
}


class SQLValidationError(ValueError):
    """Raised when generated SQL violates safety rules."""


def validate_and_normalize_sql(
    sql: str,
    max_rows: int = 100,
) -> str:
    """
    Validate one PostgreSQL SELECT statement.

    Reject unsafe queries and ensure the result limit does not
    exceed max_rows. Return normalized PostgreSQL SQL.
    """

    if not isinstance(sql, str) or not sql.strip():
        raise SQLValidationError("SQL query cannot be empty.")

    if max_rows < 1:
        raise ValueError("max_rows must be at least 1.")

    sql = sql.strip()

    # Reject Markdown fences and SQL comments.
    if "```" in sql:
        raise SQLValidationError("Markdown fences are not allowed.")

    if re.search(r"--|/\*|\*/", sql):
        raise SQLValidationError("SQL comments are not allowed.")

    # Parse the complete input, not just its first statement.
    try:
        statements = [
            statement
            for statement in sqlglot.parse(sql, read="postgres")
            if statement is not None
        ]
    except sqlglot.errors.ParseError as exc:
        raise SQLValidationError("SQL syntax is invalid.") from exc

    if len(statements) != 1:
        raise SQLValidationError(
            "Exactly one SQL statement is allowed."
        )

    query = statements[0]

    # Allow SELECT as the statement type only.
    if not isinstance(query, exp.Select):
        raise SQLValidationError("Only SELECT statements are allowed.")

    # Reject row-locking queries, such as SELECT ... FOR UPDATE.
    if query.args.get("locks"):
        raise SQLValidationError("Row-locking queries are not allowed.")

    # Reject SELECT INTO.
    if query.args.get("into") is not None:
        raise SQLValidationError("SELECT INTO is not allowed.")

    # Block dangerous operations even if nested inside a SELECT or CTE.
    forbidden_nodes = (
        exp.Insert,
        exp.Update,
        exp.Delete,
        exp.Drop,
        exp.Create,
        exp.Alter,
        exp.Command,
    )

    for node_type in forbidden_nodes:
        if next(query.find_all(node_type), None) is not None:
            raise SQLValidationError(
                "The query contains a disallowed operation."
            )

    # Only permit the four assignment tables in public or unqualified form.
    for table in query.find_all(exp.Table):
        table_name = table.name.lower()
        schema_name = (table.db or "").lower()

        if table.catalog:
            raise SQLValidationError(
                "Cross-database table references are not allowed."
            )

        if table_name not in ALLOWED_TABLES:
            raise SQLValidationError(
                f"Table is not allowed: {table_name}"
            )

        if schema_name not in ("", "public"):
            raise SQLValidationError(
                f"Schema is not allowed: {schema_name}"
            )

    # Reject known functions that can modify state or access the system.
    for function in query.find_all(exp.Func):
        function_name = (
            function.name
            if isinstance(function, exp.Anonymous)
            else function.sql_name()
        ).lower()

        if function_name in BLOCKED_FUNCTIONS:
            raise SQLValidationError(
                f"Function is not allowed: {function_name}"
            )

    # Add LIMIT if missing, or clamp a numeric LIMIT to max_rows.
    limit_node = query.args.get("limit")

    if limit_node is None:
        query.set(
            "limit",
            exp.Limit(expression=exp.Literal.number(max_rows)),
        )
    else:
        limit_value = limit_node.expression

        if (
            not isinstance(limit_value, exp.Literal)
            or not limit_value.is_number
        ):
            raise SQLValidationError(
                "LIMIT must be a numeric literal."
            )

        requested_limit = int(limit_value.this)

        if requested_limit < 0:
            raise SQLValidationError("LIMIT cannot be negative.")

        if requested_limit > max_rows:
            limit_node.set(
                "expression",
                exp.Literal.number(max_rows),
            )

    return query.sql(dialect="postgres")
