"""Deterministic, entirely fictional shop data. Money is stored as integer grosz."""

import random


SCHEMA_SQL = """
CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    country TEXT NOT NULL
);
CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0)
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    ordered_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('completed', 'pending', 'cancelled'))
);
CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0),
    PRIMARY KEY (order_id, product_id)
);
CREATE INDEX orders_customer_idx ON orders(customer_id);
CREATE INDEX orders_date_idx ON orders(ordered_at);
"""

TABLES = [
    {"name": "customers", "description": "Fictional customers; names are synthetic.",
     "columns": [{"name": n, "type": t} for n, t in
                 [("id", "INTEGER"), ("name", "TEXT"), ("country", "TEXT")]]},
    {"name": "products", "description": "Catalog prices in grosz (1 PLN = 100 grosz).",
     "columns": [{"name": n, "type": t} for n, t in
                 [("id", "INTEGER"), ("name", "TEXT"), ("category", "TEXT"), ("price_cents", "INTEGER")]]},
    {"name": "orders", "description": "Order date and completed / pending / cancelled status.",
     "columns": [{"name": n, "type": t} for n, t in
                 [("id", "INTEGER"), ("customer_id", "INTEGER"), ("ordered_at", "TEXT"), ("status", "TEXT")]]},
    {"name": "order_items", "description": "Historical sale prices; join to orders and products.",
     "columns": [{"name": n, "type": "INTEGER"} for n in
                 ["order_id", "product_id", "quantity", "unit_price_cents"]]},
]

BUSINESS_RULES = [
    "All data is fictional. Dates cover January through June 2025; use those dates, not today's date.",
    "Currency is PLN. Money is stored as integer grosz: divide cents by 100.0 for PLN.",
    "Revenue includes completed orders only: SUM(quantity * unit_price_cents) / 100.0.",
    "Use order_items.unit_price_cents for revenue, not the current products.price_cents.",
    "An order can have several item rows. The average basket value is completed revenue divided by the number of distinct completed orders.",
    "Use orders.ordered_at (YYYY-MM-DD) for dates; group months with strftime('%Y-%m', ordered_at).",
    "Products never sold means products with no order item in any completed order.",
    "Count customers with completed orders using COUNT(DISTINCT customer_id).",
    "There is no cost or expense data. For profit, net earnings or margins, explain that costs are missing. Refunds, forecasts and dates outside the dataset are also unavailable.",
    "For ambiguous questions such as 'What is our revenue?', ask for a time period or grouping.",
]


def seed_rows():
    """Return independent rows in a fixed order; no clock or external input."""
    rng = random.Random(42)
    first = ["Anna", "Piotr", "Maja", "Adam", "Zofia", "Jan", "Ewa", "Leon", "Ola", "Filip"]
    last = ["Kowalski", "Nowak", "Zielinski"]
    customers = [(i + 1, f"{first[i % 10]} {last[i // 10]}", ["Poland", "Germany", "Czechia"][i % 3])
                 for i in range(30)]
    products = [
        (1, "Mechanical keyboard", "Electronics", 34900),
        (2, "Wireless mouse", "Electronics", 12900),
        (3, "USB-C hub", "Electronics", 17900),
        (4, "Desk lamp", "Workspace", 15900),
        (5, "Laptop stand", "Workspace", 19900),
        (6, "Desk mat", "Workspace", 7900),
        (7, "Notebook set", "Stationery", 4900),
        (8, "Pen collection", "Stationery", 3900),
        (9, "Weekly planner", "Stationery", 6900),
        (10, "Travel mug", "Lifestyle", 8900),
        (11, "Canvas tote", "Lifestyle", 5900),
        (12, "Limited edition print", "Lifestyle", 11900),
    ]
    orders, items = [], []
    for month in range(1, 7):
        for j in range(30 + month * 4):
            order_id = len(orders) + 1
            status = "cancelled" if j % 11 == 0 else "pending" if j % 13 == 0 else "completed"
            orders.append((order_id, rng.randint(1, 28), f"2025-{month:02d}-{rng.randint(1, 28):02d}", status))
            for product_id in rng.sample(range(1, 12), rng.randint(1, 3)):
                catalog_price = products[product_id - 1][3]
                # Some historical prices are discounted; testing this catches a common wrong join.
                sale_price = catalog_price * (9 if order_id % 5 == 0 else 10) // 10
                items.append((order_id, product_id, rng.randint(1, 3), sale_price))
    return {"customers": customers, "products": products, "orders": orders, "order_items": items}
