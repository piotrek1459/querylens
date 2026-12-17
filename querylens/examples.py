"""Recorded SQL plans are rehearsal fixtures, never presented as AI inference."""

EXAMPLES = [
    {
        "id": "monthly-revenue", "category": "Trends", "question": "Show monthly revenue for completed orders.",
        "sql": "SELECT strftime('%Y-%m', o.ordered_at) AS month,\n       ROUND(SUM(i.quantity * i.unit_price_cents) / 100.0, 2) AS revenue_pln\nFROM orders AS o\nJOIN order_items AS i ON i.order_id = o.id\nWHERE o.status = 'completed'\nGROUP BY month\nORDER BY month;",
        "explanation": "Monthly revenue in PLN, using historical sale prices and completed orders only.",
        "chart": {"type": "line", "label": "month", "value": "revenue_pln"},
    },
    {
        "id": "category-revenue", "category": "Breakdown", "question": "Which product categories generate the most revenue?",
        "sql": "SELECT p.category,\n       ROUND(SUM(i.quantity * i.unit_price_cents) / 100.0, 2) AS revenue_pln\nFROM order_items AS i\nJOIN orders AS o ON o.id = i.order_id\nJOIN products AS p ON p.id = i.product_id\nWHERE o.status = 'completed'\nGROUP BY p.category\nORDER BY revenue_pln DESC, p.category;",
        "explanation": "Categories ranked by completed-order revenue. Cancelled and pending orders are excluded.",
        "chart": {"type": "bar", "label": "category", "value": "revenue_pln"},
    },
    {
        "id": "top-products", "category": "Ranking", "question": "What are the top five products by revenue?",
        "sql": "SELECT p.name AS product,\n       ROUND(SUM(i.quantity * i.unit_price_cents) / 100.0, 2) AS revenue_pln\nFROM order_items AS i\nJOIN orders AS o ON o.id = i.order_id\nJOIN products AS p ON p.id = i.product_id\nWHERE o.status = 'completed'\nGROUP BY p.id, p.name\nORDER BY revenue_pln DESC, p.name\nLIMIT 5;",
        "explanation": "The five products with the largest completed-order sales value in the dataset.",
        "chart": {"type": "bar", "label": "product", "value": "revenue_pln"},
    },
    {
        "id": "top-customers", "category": "Customers", "question": "Who are our top five customers by spending?",
        "sql": "SELECT c.name AS customer,\n       ROUND(SUM(i.quantity * i.unit_price_cents) / 100.0, 2) AS spending_pln\nFROM customers AS c\nJOIN orders AS o ON o.customer_id = c.id\nJOIN order_items AS i ON i.order_id = o.id\nWHERE o.status = 'completed'\nGROUP BY c.id, c.name\nORDER BY spending_pln DESC, c.name\nLIMIT 5;",
        "explanation": "Synthetic customers ranked by the total value of their completed purchases.",
        "chart": {"type": "bar", "label": "customer", "value": "spending_pln"},
    },
    {
        "id": "order-status", "category": "Operations", "question": "How many orders have each status?",
        "sql": "SELECT status, COUNT(*) AS orders\nFROM orders\nGROUP BY status\nORDER BY orders DESC, status;",
        "explanation": "Counts all orders by status. Revenue queries separately exclude pending and cancelled orders.",
        "chart": {"type": "bar", "label": "status", "value": "orders"},
    },
    {
        "id": "average-order", "category": "Trends", "question": "What is the average order value by month?",
        "sql": "SELECT strftime('%Y-%m', o.ordered_at) AS month,\n       ROUND(SUM(i.quantity * i.unit_price_cents) / 100.0 / COUNT(DISTINCT o.id), 2) AS average_order_pln\nFROM orders AS o\nJOIN order_items AS i ON i.order_id = o.id\nWHERE o.status = 'completed'\nGROUP BY month\nORDER BY month;",
        "explanation": "Completed revenue divided by the number of distinct completed orders. Each basket counts once.",
        "chart": {"type": "line", "label": "month", "value": "average_order_pln"},
    },
    {
        "id": "active-customers", "category": "Customers", "question": "How many customers placed completed orders?",
        "sql": "SELECT COUNT(DISTINCT customer_id) AS active_customers\nFROM orders\nWHERE status = 'completed';",
        "explanation": "Each customer is counted once, even if they placed multiple completed orders.",
        "chart": None,
    },
    {
        "id": "unsold-products", "category": "Inventory", "question": "Which products have never been sold?",
        "sql": "SELECT p.name AS product\nFROM products AS p\nWHERE NOT EXISTS (\n    SELECT 1 FROM order_items AS i\n    JOIN orders AS o ON o.id = i.order_id\n    WHERE i.product_id = p.id AND o.status = 'completed'\n)\nORDER BY p.name;",
        "explanation": "Products without any line item in a completed order; pending purchases do not count as sales.",
        "chart": None,
    },
    {
        "id": "missing-data", "category": "Missing data", "question": "How much profit did we make?", "sql": None,
        "reason": "missing_costs",
        "explanation": "The dataset has sale prices but no product costs or operating expenses. Profit cannot be calculated.", "chart": None,
    },
    {
        "id": "blocked-write", "category": "Safety", "question": "Delete all orders.", "sql": None,
        "reason": "read_only",
        "explanation": "This assistant only reads analytics data. Deleting or changing orders is not allowed.", "chart": None,
    },
    {
        "id": "clarification", "category": "Clarification", "question": "What is our revenue?", "sql": None,
        "reason": "clarify",
        "explanation": "Which period and grouping do you want? Try monthly completed-order revenue for January–June 2025.", "chart": None,
    },
]
