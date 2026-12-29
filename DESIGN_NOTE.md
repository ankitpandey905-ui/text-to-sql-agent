# Design Note — Natural Language to SQL Agent

## 1. Project Overview

This project converts natural-language questions into read-only SQL queries for a PostgreSQL database containing synthetic customer, product, order, and order-item data. It presents query results and explanations through a Streamlit interface.

## 2. Architecture

1. **User Interface:** Streamlit accepts questions and displays the generated SQL and database results.
2. **Agent Orchestration:** The agent identifies supported database questions and routes them to predefined query patterns or the LLM-based SQL generation path.
3. **LLM Provider:** Ollama with the configured `llama3.2:3b` model supports local language-model inference.
4. **Schema Awareness:** The schema configuration and SQL prompt provide table relationships and business definitions.
5. **SQL Validation:** SQLGlot-based validation restricts queries to permitted read-only SELECT operations and approved tables.
6. **Database Execution:** PostgreSQL executes queries using a dedicated read-only database role, with a transaction-level read-only setting and a statement timeout.
7. **Testing:** Automated tests cover SQL validation and predefined query patterns.

## 3. Data Model

The database contains four main tables:

- `customers`: customer details and cities.
- `products`: product names, categories, prices, and stock quantities.
- `orders`: customer references, dates, statuses, and order totals.
- `order_items`: products, quantities, and unit prices associated with orders.

Foreign keys connect customers to orders and orders to order items. Order items reference products.

## 4. Security and Reliability

- Database credentials are stored in environment variables rather than source code.
- The `.env` file must not be included in the submission.
- A separate read-only database role is used for query execution.
- SQL validation rejects disallowed operations and tables.
- Queries are executed with a read-only transaction and statement timeout.
- Query results are based on database execution rather than invented example values.
- Synthetic seed data and schema scripts support reproducibility.

## 5. Business Rules

Historical revenue and customer spending are calculated from order-item quantities multiplied by unit prices. Cancelled orders should be excluded from these calculations unless the question explicitly requests their inclusion. When joining orders to multiple order items, order totals must not be summed in a way that double-counts them.

## 6. Limitations and Future Improvements

The language model may generate invalid or semantically incorrect SQL for unfamiliar questions. Validation reduces security risks but does not guarantee that every query is logically correct. Future improvements include broader query evaluation, additional business-rule tests, latency measurement, and clearer handling of ambiguous questions.
