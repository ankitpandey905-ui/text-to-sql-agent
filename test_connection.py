import os
import pg8000
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL missing hai. Apni .env file check karo."
    )

try:
    # Connection URL ko parse karne ke liye
    from urllib.parse import urlparse, unquote

    parsed = urlparse(DATABASE_URL)

    connection = pg8000.connect(
        host=parsed.hostname,
        port=parsed.port or 5432,
        database=parsed.path.lstrip("/"),
        user=unquote(parsed.username or ""),
        password=unquote(parsed.password or ""),
        ssl_context=True,
        timeout=15,
    )

    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            current_database(),
            (SELECT COUNT(*) FROM public.customers),
            (SELECT COUNT(*) FROM public.products),
            (SELECT COUNT(*) FROM public.orders),
            (SELECT COUNT(*) FROM public.order_items)
    """)

    result = cursor.fetchone()

    print("Database connection successful!")
    print("Database:", result[0])
    print("Customers:", result[1])
    print("Products:", result[2])
    print("Orders:", result[3])
    print("Order Items:", result[4])

    cursor.close()
    connection.close()

except Exception as error:
    print("Database connection failed.")
    print("Error:", error)
    