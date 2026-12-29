
import os
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

import psycopg
from dotenv import load_dotenv


SEED = 42
TARGET_CUSTOMERS = 25
TARGET_PRODUCTS = 20
TARGET_ORDERS = 85

# Fixed reference date makes seeded dates reproducible.
REFERENCE_END = datetime(2026, 10, 16, 23, 59, 59, tzinfo=timezone.utc)
REFERENCE_START = REFERENCE_END - timedelta(days=180)

STATUSES = ["Pending", "Completed", "Cancelled", "Shipped"]

CITIES = [
    "Mumbai", "Pune", "Delhi", "Bengaluru",
    "Hyderabad", "Chennai", "Jaipur", "Ahmedabad",
]

PRODUCT_CATALOG = [
    ("Product 01", "Grains", "45.00", 25),
    ("Product 02", "Grains", "52.50", 7),
    ("Product 03", "Grains", "68.00", 40),
    ("Product 04", "Grains", "39.99", 12),
    ("Product 05", "Pulses", "95.00", 5),
    ("Product 06", "Pulses", "110.00", 35),
    ("Product 07", "Pulses", "125.00", 18),
    ("Product 08", "Pulses", "88.50", 9),
    ("Product 09", "Oilseeds", "140.00", 22),
    ("Product 10", "Oilseeds", "155.00", 4),
    ("Product 11", "Oilseeds", "175.00", 31),
    ("Product 12", "Oilseeds", "132.00", 16),
    ("Product 13", "Snacks", "30.00", 50),
    ("Product 14", "Snacks", "42.00", 8),
    ("Product 15", "Snacks", "55.00", 20),
    ("Product 16", "Snacks", "65.00", 3),
    ("Product 17", "Beverages", "25.00", 60),
    ("Product 18", "Beverages", "35.00", 6),
    ("Product 19", "Beverages", "48.00", 27),
    ("Product 20", "Beverages", "60.00", 14),
]


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def ensure_customers(cur) -> int:
    """Add missing synthetic customers without deleting existing data."""

    cur.execute("SELECT name, city FROM public.customers")
    existing = cur.fetchall()
    names = {str(name) for name, _ in existing}
    cities = {str(city).strip().casefold() for _, city in existing}
    added = 0
    number = 1

    while (
        len(existing) + added < TARGET_CUSTOMERS
        or len(cities) < 4
        or "pune" not in cities
    ):
        name = f"Customer {number}"
        if name in names:
            name = f"Assignment Customer {number:03d}"

        if "pune" not in cities and len(existing) + added >= TARGET_CUSTOMERS:
            city = "Pune"
        else:
            city = CITIES[(number - 1) % len(CITIES)]

        if name not in names:
            cur.execute(
                """
                INSERT INTO public.customers (name, city)
                VALUES (%s, %s)
                """,
                (name, city),
            )
            names.add(name)
            cities.add(city.casefold())
            added += 1

        number += 1

    return added


def ensure_products(cur) -> int:
    """Ensure sufficient products, categories, and low-stock examples."""

    cur.execute(
        "SELECT name, category, stock_quantity FROM public.products"
    )
    existing = cur.fetchall()
    names = {str(row[0]) for row in existing}
    categories = {str(row[1]) for row in existing}
    added = 0

    def add_product(name, category, price, stock):
        nonlocal added

        cur.execute(
            """
            INSERT INTO public.products
                (name, category, unit_price, stock_quantity)
            VALUES (%s, %s, %s, %s)
            """,
            (name, category, money(price), stock),
        )
        names.add(name)
        categories.add(category)
        added += 1

    # Fill the minimum catalogue size.
    for name, category, price, stock in PRODUCT_CATALOG:
        if len(existing) + added >= TARGET_PRODUCTS:
            break
        if name not in names:
            add_product(name, category, price, stock)

    # Ensure at least four categories without altering existing products.
    fallback_index = 1
    while len(categories) < 4:
        category = ["Grains", "Pulses", "Oilseeds", "Snacks"][
            (fallback_index - 1) % 4
        ]
        name = f"Assignment Product {fallback_index:03d}"

        if category not in categories and name not in names:
            add_product(name, category, "75.00", 12)

        fallback_index += 1

    # Ensure there is at least one example of stock below 10.
    if not any(int(row[2]) < 10 for row in existing):
        cur.execute(
            "SELECT EXISTS (SELECT 1 FROM public.products "
            "WHERE stock_quantity < 10)"
        )
        already_low_stock = cur.fetchone()[0]

        if not already_low_stock:
            category = next(iter(categories), "Grains")
            name = "Assignment Low-Stock Product"
            while name in names:
                name += " X"

            add_product(name, category, "49.00", 5)

    return added


def seed_orders(cur, rng: random.Random) -> int:
    """Add orders until the minimum target is reached."""

    cur.execute("SELECT COUNT(*) FROM public.orders")
    existing_orders = cur.fetchone()[0]
    orders_to_add = max(0, TARGET_ORDERS - existing_orders)

    if orders_to_add == 0:
        return 0

    cur.execute("SELECT id FROM public.customers ORDER BY id")
    customers = [row[0] for row in cur.fetchall()]

    cur.execute(
        """
        SELECT id, name, category, unit_price, stock_quantity
        FROM public.products
        ORDER BY id
        """
    )
    products = cur.fetchall()

    if not customers or not products:
        raise RuntimeError("Customers and products are required.")

    cur.execute("SELECT DISTINCT status FROM public.orders")
    existing_statuses = {row[0] for row in cur.fetchall()}
    missing_statuses = [
        status for status in STATUSES
        if status not in existing_statuses
    ]

    duration_seconds = int(
        (REFERENCE_END - REFERENCE_START).total_seconds()
    )

    for _ in range(orders_to_add):
        customer_id = rng.choice(customers)
        order_date = REFERENCE_START + timedelta(
            seconds=rng.randint(0, duration_seconds)
        )

        if missing_statuses:
            status = missing_statuses.pop(0)
        else:
            status = rng.choice(STATUSES)

        item_count = min(rng.randint(1, 3), len(products))
        selected_products = rng.sample(products, item_count)

        items = []
        total = Decimal("0.00")

        for product_id, _, _, unit_price, _ in selected_products:
            quantity = rng.randint(1, 5)
            price = money(unit_price)
            total += price * quantity
            items.append((product_id, quantity, price))

        cur.execute(
            """
            INSERT INTO public.orders
                (customer_id, order_date, status, total_amount)
            VALUES (%s, %s, %s, %s)
            RETURNING id
            """,
            (customer_id, order_date, status, money(total)),
        )
        order_id = cur.fetchone()[0]

        for product_id, quantity, price in items:
            cur.execute(
                """
                INSERT INTO public.order_items
                    (order_id, product_id, quantity, unit_price)
                VALUES (%s, %s, %s, %s)
                """,
                (order_id, product_id, quantity, price),
            )

    return orders_to_add


def main():
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL is missing from .env")

    rng = random.Random(SEED)

    # Schema must be created first using db/schema.sql.
    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            customers_added = ensure_customers(cur)
            products_added = ensure_products(cur)
            orders_added = seed_orders(cur, rng)

            cur.execute("SELECT COUNT(*) FROM public.customers")
            customer_count = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM public.products")
            product_count = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM public.orders")
            order_count = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM public.order_items")
            item_count = cur.fetchone()[0]

            # Verify order totals equal the sum of their items.
            cur.execute(
                """
                SELECT COUNT(*)
                FROM public.orders o
                WHERE ABS(
                    o.total_amount - COALESCE(
                        (
                            SELECT SUM(oi.quantity * oi.unit_price)
                            FROM public.order_items oi
                            WHERE oi.order_id = o.id
                        ),
                        0
                    )
                ) > 0.01
                """
            )
            mismatched_totals = cur.fetchone()[0]

            cur.execute(
                """
                SELECT COUNT(*)
                FROM public.orders o
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM public.order_items oi
                    WHERE oi.order_id = o.id
                )
                """
            )
            orders_without_items = cur.fetchone()[0]

            if mismatched_totals or orders_without_items:
                raise RuntimeError(
                    "Seed validation failed: "
                    f"{mismatched_totals} incorrect totals, "
                    f"{orders_without_items} orders without items."
                )

            print(f"Customers added: {customers_added}")
            print(f"Products added: {products_added}")
            print(f"Orders added: {orders_added}")
            print(f"Customers total: {customer_count}")
            print(f"Products total: {product_count}")
            print(f"Orders total: {order_count}")
            print(f"Order items total: {item_count}")
            print(f"Incorrect order totals: {mismatched_totals}")
            print(f"Orders without items: {orders_without_items}")


if __name__ == "__main__":
    main()
