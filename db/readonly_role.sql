
-- Read-only PostgreSQL role for the Natural Language to SQL Agent.
-- Run as a database administrator.
--
-- For a fresh database, replace the password placeholder below
-- with a strong, unique password before running this script.
-- This script does not reset the password of an existing role.

DO $$
DECLARE
    role_password TEXT := 'REPLACE_WITH_A_STRONG_UNIQUE_PASSWORD';
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_roles
        WHERE rolname = 'ai_agent_readonly'
    ) THEN
        IF role_password = 'REPLACE_WITH_A_STRONG_UNIQUE_PASSWORD' THEN
            RAISE EXCEPTION
                'Replace the role password placeholder before creating the role.';
        END IF;

        EXECUTE format(
            'CREATE ROLE ai_agent_readonly WITH LOGIN PASSWORD %L
             NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT',
            role_password
        );
    END IF;
END
$$;

-- Database and schema access.
GRANT CONNECT ON DATABASE postgres TO ai_agent_readonly;
GRANT USAGE ON SCHEMA public TO ai_agent_readonly;

-- Read access only to the four business tables.
GRANT SELECT ON TABLE
    public.customers,
    public.products,
    public.orders,
    public.order_items
TO ai_agent_readonly;

-- Limit each SQL statement to 10 seconds.
ALTER ROLE ai_agent_readonly
SET statement_timeout = '10s';

-- Add SELECT policies where RLS is enabled.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'customers'
          AND policyname = 'ai_agent_readonly_select_customers'
    ) THEN
        EXECUTE 'CREATE POLICY ai_agent_readonly_select_customers
            ON public.customers FOR SELECT
            TO ai_agent_readonly USING (true)';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'products'
          AND policyname = 'ai_agent_readonly_select_products'
    ) THEN
        EXECUTE 'CREATE POLICY ai_agent_readonly_select_products
            ON public.products FOR SELECT
            TO ai_agent_readonly USING (true)';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'orders'
          AND policyname = 'ai_agent_readonly_select_orders'
    ) THEN
        EXECUTE 'CREATE POLICY ai_agent_readonly_select_orders
            ON public.orders FOR SELECT
            TO ai_agent_readonly USING (true)';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'order_items'
          AND policyname = 'ai_agent_readonly_select_order_items'
    ) THEN
        EXECUTE 'CREATE POLICY ai_agent_readonly_select_order_items
            ON public.order_items FOR SELECT
            TO ai_agent_readonly USING (true)';
    END IF;
END
$$;
