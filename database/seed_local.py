from pathlib import Path
from random import Random
from sqlite3 import connect

DB_PATH = Path("data/demo.db")
SCHEMA_PATH = Path("database/schema.sql")
RNG = Random(42)


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = connect(DB_PATH)
    cursor = connection.cursor()
    cursor.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    regions = [
        (1, "West", "United States", "Maya Chen"),
        (2, "South", "United States", "Arjun Mehta"),
        (3, "Northeast", "United States", "Nora Patel"),
        (4, "Midwest", "United States", "Leo Brooks"),
        (5, "International", "Global", "Sofia Alvarez"),
    ]
    customers = [
        (1, "Aster Foods", "Enterprise", 1, "2025-01-12", "active"),
        (2, "Bluepeak Retail", "Midmarket", 2, "2025-02-03", "active"),
        (3, "Civic Labs", "Startup", 3, "2025-03-18", "active"),
        (4, "Delta Works", "Enterprise", 4, "2025-04-22", "active"),
        (5, "Evergreen Health", "Enterprise", 3, "2025-05-09", "active"),
        (6, "Forge Supply", "Midmarket", 4, "2025-06-15", "active"),
        (7, "Harbor Finance", "Enterprise", 1, "2025-07-01", "active"),
        (8, "Ion Mobility", "Startup", 5, "2025-07-19", "active"),
        (9, "Juniper Schools", "Midmarket", 2, "2025-08-11", "active"),
        (10, "Keystone Media", "Startup", 1, "2025-09-04", "paused"),
        (11, "Lumen Energy", "Enterprise", 5, "2025-10-21", "active"),
        (12, "Metro Logistics", "Midmarket", 4, "2025-11-02", "active"),
    ]
    sales_reps = [
        (1, "Priya Shah", 1, 240000.0, "2024-02-10"),
        (2, "Ethan Wright", 2, 180000.0, "2024-04-18"),
        (3, "Sam Rivera", 3, 210000.0, "2023-11-05"),
        (4, "Nina Kapoor", 4, 195000.0, "2024-08-26"),
        (5, "Omar Haddad", 5, 230000.0, "2023-09-14"),
    ]
    categories = [
        (1, "Analytics"),
        (2, "Automation"),
        (3, "Security"),
        (4, "Data Platform"),
        (5, "Support"),
    ]
    products = [
        (1, "Insight Dashboard", 1, 120.0, 300.0, 1),
        (2, "Forecast Engine", 1, 180.0, 450.0, 1),
        (3, "Workflow Builder", 2, 90.0, 260.0, 1),
        (4, "Invoice Autopilot", 2, 75.0, 220.0, 1),
        (5, "Access Guard", 3, 130.0, 360.0, 1),
        (6, "Audit Trail Pro", 3, 160.0, 420.0, 1),
        (7, "Data Sync Hub", 4, 210.0, 520.0, 1),
        (8, "Warehouse Connector", 4, 240.0, 610.0, 1),
        (9, "Premium Support", 5, 70.0, 180.0, 1),
        (10, "Migration Package", 5, 260.0, 750.0, 1),
    ]
    campaigns = [
        (1, "Q1 Expansion", "email", "2026-01-01", "2026-03-31", 18500.0),
        (2, "Security Webinar", "webinar", "2026-02-01", "2026-04-15", 12200.0),
        (3, "Spring Partner Push", "partner", "2026-03-01", "2026-05-31", 24800.0),
        (4, "Search Always-On", "paid_search", "2026-01-01", "2026-06-30", 31400.0),
        (5, "Customer Referral", "referral", "2026-01-15", "2026-06-30", 7300.0),
    ]

    cursor.executemany("INSERT INTO regions VALUES (?, ?, ?, ?)", regions)
    cursor.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)", customers)
    cursor.executemany("INSERT INTO sales_reps VALUES (?, ?, ?, ?, ?)", sales_reps)
    cursor.executemany("INSERT INTO categories VALUES (?, ?)", categories)
    cursor.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?)", products)
    cursor.executemany("INSERT INTO campaigns VALUES (?, ?, ?, ?, ?, ?)", campaigns)

    orders = []
    order_items = []
    payments = []
    returns = []
    tickets = []
    order_id = 1001
    item_id = 5001
    payment_id = 9001
    return_id = 12001
    ticket_id = 15001
    statuses = ["paid", "paid", "paid", "pending", "refunded"]
    payment_methods = ["card", "ach", "wire", "card"]

    for month in range(1, 7):
        for customer in customers:
            if customer[5] == "paused" and month > 3:
                continue
            region_id = customer[3]
            sales_rep_id = region_id if region_id <= 5 else 1
            campaign_id = RNG.choice([1, 2, 3, 4, 5, None])
            order_date = f"2026-{month:02d}-{RNG.randint(2, 26):02d}"
            status = RNG.choice(statuses)
            discount_pct = RNG.choice([0.0, 0.05, 0.08, 0.10, 0.15])
            orders.append(
                (order_id, customer[0], sales_rep_id, campaign_id, order_date, status, discount_pct)
            )

            order_total = 0.0
            for product_id in RNG.sample(range(1, 11), RNG.randint(2, 4)):
                quantity = RNG.randint(1, 8)
                list_price = products[product_id - 1][4]
                unit_price = round(list_price * (1 - discount_pct), 2)
                order_items.append((item_id, order_id, product_id, quantity, unit_price))
                line_total = quantity * unit_price
                order_total += line_total

                if status == "refunded" or RNG.random() < 0.08:
                    returned_qty = 1 if quantity == 1 else RNG.randint(1, min(2, quantity))
                    refund_amount = round(returned_qty * unit_price, 2)
                    returns.append(
                        (
                            return_id,
                            item_id,
                            f"2026-{min(month + 1, 6):02d}-{RNG.randint(1, 27):02d}",
                            returned_qty,
                            RNG.choice(["defective", "wrong_fit", "late_delivery", "duplicate_order"]),
                            refund_amount,
                        )
                    )
                    return_id += 1
                item_id += 1

            paid_amount = 0.0 if status == "pending" else round(order_total, 2)
            payments.append(
                (
                    payment_id,
                    order_id,
                    f"2026-{month:02d}-{RNG.randint(3, 28):02d}",
                    paid_amount,
                    RNG.choice(payment_methods),
                    "pending" if status == "pending" else "settled",
                )
            )
            payment_id += 1

            if RNG.random() < 0.35:
                tickets.append(
                    (
                        ticket_id,
                        customer[0],
                        order_id,
                        f"2026-{month:02d}-{RNG.randint(3, 27):02d}",
                        None if RNG.random() < 0.25 else f"2026-{month:02d}-{RNG.randint(4, 28):02d}",
                        RNG.choice(["low", "medium", "high", "urgent"]),
                        RNG.choice(["billing", "delivery", "technical", "returns", "training"]),
                        RNG.choice(["open", "resolved", "resolved", "waiting_on_customer"]),
                        RNG.choice([None, 2, 3, 4, 5]),
                    )
                )
                ticket_id += 1

            order_id += 1

    cursor.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?)", orders)
    cursor.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", order_items)
    cursor.executemany("INSERT INTO payments VALUES (?, ?, ?, ?, ?, ?)", payments)
    cursor.executemany("INSERT INTO returns VALUES (?, ?, ?, ?, ?, ?)", returns)
    cursor.executemany(
        "INSERT INTO support_tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        tickets,
    )

    connection.commit()
    connection.close()
    print(
        f"Seeded {DB_PATH}: {len(customers)} customers, {len(orders)} orders, "
        f"{len(order_items)} items, {len(returns)} returns, {len(tickets)} tickets"
    )


if __name__ == "__main__":
    main()
