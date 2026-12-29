
import os

import psycopg
from dotenv import load_dotenv

from app.sql.validator import validate_and_normalize_sql


def execute_readonly_query(sql: str) -> dict:
    """
    Validate SQL and execute it in a read-only PostgreSQL transaction.

    Returns:
        A dictionary containing column names and result rows.
    """
    load_dotenv()

    database_url = os.getenv("AI_DATABASE_URL")
    if not database_url:
        raise RuntimeError("AI_DATABASE_URL is not configured.")

    safe_sql = validate_and_normalize_sql(sql, max_rows=100)

    with psycopg.connect(
        database_url,
        connect_timeout=15,
    ) as conn:
        # This must be the first SQL command in the transaction.
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '10s'")

        with conn.cursor() as cur:
            cur.execute(safe_sql)

            columns = (
                [description.name for description in cur.description]
                if cur.description
                else []
            )
            rows = [
                dict(zip(columns, row))
                for row in cur.fetchall()
            ]

        # The connection context closes the transaction cleanly.
        return {
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
        }
