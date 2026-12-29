
# Natural Language to SQL AI Agent

A Streamlit-based AI assistant that converts natural-language questions
into PostgreSQL queries, validates the generated SQL, executes it using a
read-only Supabase PostgreSQL account, and presents the results.

## Features

- Natural-language questions about customers, products, orders, revenue,
  and inventory.
- Local LLM inference using Ollama.
- Configurable LLM provider interface.
- Schema-aware SQL generation using YAML configuration.
- SQL validation using SQLGlot.
- Read-only database transactions and statement timeouts.
- Maximum query result limit of 100 rows.
- Intent classification for answerable, ambiguous, and out-of-scope requests.
- Retry handling for certain SQL generation and execution errors.
- Streamlit chat interface with expandable SQL and query results.
- Automated tests for SQL validation and security rules.

## Technology Stack

- Python 3.11+
- Streamlit
- Ollama
- Llama 3.2 3B
- Psycopg 3
- Supabase PostgreSQL
- SQLGlot
- PyYAML
- python-dotenv
- pytest

## Architecture

The application follows this workflow:

1. The user submits a natural-language question.
2. The agent classifies the question.
3. The prompt builder supplies the database schema and business definitions.
4. The configured LLM generates PostgreSQL SQL.
5. SQLGlot validates the generated query.
6. The executor uses a read-only transaction to run the query.
7. The application formats and presents the answer and query results.

## Project Structure

```text
text-to-sql-agent/
├── app/
│   ├── agent.py
│   ├── agent_runner.py
│   ├── llm/
│   │   ├── base.py
│   │   ├── factory.py
│   │   ├── ollama_provider.py
│   │   └── groq_provider.py
│   ├── prompts/
│   │   └── sql_prompt.py
│   └── sql/
│       ├── validator.py
│       └── executor.py
├── db/
│   ├── schema.sql
│   └── seed.py
├── schema/
│   └── schema.yaml
├── tests/
│   └── test_sql_validator.py
├── streamlit_app.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Prerequisites

- Python 3.11 or later.
- Git.
- Ollama installed and running.
- The `llama3.2:3b` model pulled through Ollama.
- A Supabase PostgreSQL project.
- A dedicated read-only database role for application queries.

## Installation

### 1. Clone or copy the project

Open a terminal in the project directory.

### 2. Create and activate a virtual environment

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install Python dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Install the local model

```powershell
ollama pull llama3.2:3b
ollama list
```

Confirm that `llama3.2:3b` appears in the model list.

### 5. Configure environment variables

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Edit `.env` locally and configure:

- `LLM_PROVIDER=ollama`
- `OLLAMA_MODEL=llama3.2:3b`
- `OLLAMA_BASE_URL=http://127.0.0.1:11434`
- `DATABASE_URL` for database administration and seeding.
- `AI_DATABASE_URL` for read-only application queries.

Use the correct credentials and connection details for your Supabase project.
Do not commit `.env` or share its contents.

## Database Setup

The database uses four tables:

- `customers`
- `products`
- `orders`
- `order_items`

The relationships connect customers to their orders and orders to their
purchased products.

The schema configuration in `schema/schema.yaml` documents the tables,
relationships, and business definitions.

Review `db/schema.sql` before running it. The file uses
`CREATE TABLE IF NOT EXISTS`; this does not alter an existing table's
definition or repair missing constraints.

The seed script adds synthetic order data as needed to reach its target.
Review `db/seed.py` before running it against any database. Use a suitable
database connection for seeding, not the application's read-only account.

The application should connect using `AI_DATABASE_URL`, which must
authenticate as the dedicated read-only role.

## Run the Application

From the project directory:

```powershell
python -m streamlit run .\streamlit_app.py
```

Open the local URL displayed by Streamlit.

## Example Questions

- How many orders are there in total?
- Show the top 5 customers by spending.
- Which products have less than 10 units in stock?
- Show pending orders from Pune.
- What is the average order value for completed orders?
- Show monthly revenue for the last 3 months.
- Show the latest 5 orders with customer names.
- Find customers who have never placed an order.

Results depend on the contents of the configured database.

## SQL Safety

The application includes multiple safety layers:

1. SQLGlot validates generated SQL before execution.
2. Only SELECT queries against the allowed business tables are permitted.
3. Multi-statement queries, disallowed tables, comments, selected dangerous
   functions, SELECT INTO, and row-locking queries are rejected.
4. Query results are limited to at most 100 rows.
5. The executor uses a read-only PostgreSQL transaction.
6. A statement timeout limits the time spent executing a query.
7. The database role has SELECT permissions on the four business tables.

SQL validation is not a substitute for database permissions. Keep both
application-level and database-level protections enabled.

## Run Tests

Run the existing automated test suite:

```powershell
python -m pytest -v
```

The SQL validator tests cover safe queries, statement restrictions,
disallowed tables, dangerous functions, comment rejection, and row limits.

## Limitations

- SQL correctness depends partly on the selected LLM and prompt quality.
- Ambiguous questions may require clarification.
- A valid SQL query can still express the wrong business metric.
- Local inference performance depends on the available hardware.
- The application should be tested against the actual database before
  being used for business decisions.

## Security Checklist

- Keep `.env` out of version control.
- Never commit database passwords or API keys.
- Use `AI_DATABASE_URL` for application queries.
- Use a dedicated read-only database role.
- Do not disable SQL validation to make a query succeed.
- Verify generated SQL and results when testing new business metrics.
