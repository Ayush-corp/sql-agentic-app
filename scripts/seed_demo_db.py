from pathlib import Path
from sqlite3 import connect

DB_PATH = Path("data/demo.db")


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = connect(DB_PATH)
    cursor = connection.cursor()

    cursor.executescript(
        """
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS customers;

        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            segment TEXT NOT NULL,
            region TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            order_date TEXT NOT NULL,
            revenue REAL NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );
        """
    )

    cursor.executemany(
        "INSERT INTO customers VALUES (?, ?, ?, ?, ?)",
        [
            (1, "Aster Foods", "Enterprise", "West", "2025-01-12"),
            (2, "Bluepeak Retail", "Midmarket", "South", "2025-02-03"),
            (3, "Civic Labs", "Startup", "Northeast", "2025-03-18"),
            (4, "Delta Works", "Enterprise", "Midwest", "2025-04-22"),
        ],
    )
    cursor.executemany(
        "INSERT INTO orders VALUES (?, ?, ?, ?, ?)",
        [
            (101, 1, "2026-01-05", 18420.50, "paid"),
            (102, 1, "2026-02-14", 22110.00, "paid"),
            (103, 2, "2026-02-21", 7820.25, "paid"),
            (104, 3, "2026-03-02", 3120.00, "pending"),
            (105, 4, "2026-03-18", 16640.75, "paid"),
            (106, 2, "2026-04-03", 9450.00, "refunded"),
        ],
    )

    connection.commit()
    connection.close()
    print(f"Seeded {DB_PATH}")


if __name__ == "__main__":
    main()
