"""Database generator and question templates for the Text-to-SQL environment.

- `gen_rows(db_seed)`      : deterministic rows for 3 tables (customers, orders, products).
- `open_db(db_seed)`       : fresh in-memory SQLite DB, read-only (query_only + authorizer).
- `run_sql(db_seed, sql)`  : run one statement, return {"ok", "rows", "columns", "error"}.
- `TEMPLATES`              : question templates, each with a reference SQL (`ref_sql`).

Snapshot A of a task uses db_seed = seed, snapshot B uses db_seed = seed + SNAPSHOT_B_OFFSET
(same schema, different data) so a model that hardcodes snapshot-A results fails on B.
"""
from __future__ import annotations

import random
import sqlite3
import time
from dataclasses import dataclass
from typing import Callable

SNAPSHOT_B_OFFSET = 10_000
DEFAULT_TIMEOUT_S = 2.0

SCHEMA_SQL = """\
CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,          -- unique first name, e.g. 'Alice'
    city TEXT NOT NULL,          -- one of: Hanoi, Saigon, Danang, Hue, Cantho, Haiphong
    signup_year INTEGER NOT NULL -- 2018..2024
);
CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,          -- unique product name
    category TEXT NOT NULL,      -- one of: books, electronics, toys, clothing, food
    price REAL NOT NULL          -- unit price
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,   -- 1..5
    order_date TEXT NOT NULL,    -- 'YYYY-MM-DD', year 2024
    status TEXT NOT NULL         -- one of: pending, shipped, delivered, cancelled
);
"""

CITIES = ["Hanoi", "Saigon", "Danang", "Hue", "Cantho", "Haiphong"]
CATEGORIES = ["books", "electronics", "toys", "clothing", "food"]
STATUSES = ["pending", "shipped", "delivered", "cancelled"]
CUSTOMER_NAMES = [
    "Alice", "Bob", "Carol", "David", "Emma", "Frank", "Grace", "Henry", "Ivy", "Jack",
    "Kate", "Leo", "Mia", "Nam", "Olivia", "Peter", "Quinn", "Rosa", "Sam", "Tina",
    "Uma", "Victor", "Wendy", "Xuan", "Yen", "Zack", "Anh", "Binh", "Chi", "Dung",
    "Giang", "Hoa", "Khanh", "Lan", "Minh", "Ngoc", "Phuong", "Quang", "Thao", "Vy",
]
_ADJ = ["Red", "Blue", "Mini", "Super", "Classic", "Smart", "Eco", "Gold"]
_NOUN = ["Lamp", "Book", "Phone", "Robot", "Shirt", "Tea", "Puzzle", "Watch"]
PRODUCT_NAMES = [f"{a} {n}" for a in _ADJ for n in _NOUN]  # 64 unique names


# --------------------------------------------------------------------------- data

def gen_rows(db_seed: int) -> dict[str, list[tuple]]:
    """Deterministic rows for one DB snapshot. Each table has 10-30 rows."""
    rng = random.Random(db_seed)
    n_c = rng.randint(12, 30)
    n_p = rng.randint(10, 25)
    n_o = rng.randint(20, 30)

    names = rng.sample(CUSTOMER_NAMES, n_c)
    customers = [(i + 1, names[i], rng.choice(CITIES), rng.randint(2018, 2024)) for i in range(n_c)]

    pnames = rng.sample(PRODUCT_NAMES, n_p)
    prices = [x / 2 for x in rng.sample(range(10, 1000), n_p)]  # unique: 5.0 .. 499.5
    products = [(i + 1, pnames[i], rng.choice(CATEGORIES), prices[i]) for i in range(n_p)]

    orders = []
    for i in range(n_o):
        date = f"2024-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
        orders.append((i + 1, rng.randint(1, n_c), rng.randint(1, n_p), rng.randint(1, 5), date,
                       rng.choice(STATUSES)))
    return {"customers": customers, "products": products, "orders": orders}


# Only these authorizer actions are allowed once the DB is filled (pure reads).
_ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    getattr(sqlite3, "SQLITE_RECURSIVE", 33),
}


def _authorizer(action, *_):
    return sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


def open_db(db_seed: int) -> sqlite3.Connection:
    """Fresh in-memory DB for `db_seed`, locked to read-only before it is returned.

    Two locks: `PRAGMA query_only` (no writes) and an authorizer that denies everything
    except SELECT/READ/FUNCTION/RECURSIVE (blocks ATTACH, PRAGMA, CREATE TEMP, ...).
    Every call builds a new DB, so nothing a query does can leak into the next call.
    """
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA_SQL)
    rows = gen_rows(db_seed)
    conn.executemany("INSERT INTO customers VALUES (?,?,?,?)", rows["customers"])
    conn.executemany("INSERT INTO products VALUES (?,?,?,?)", rows["products"])
    conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)", rows["orders"])
    conn.commit()
    conn.execute("PRAGMA query_only = ON")
    conn.set_authorizer(_authorizer)
    return conn


def run_sql(db_seed: int, sql: str, timeout_s: float = DEFAULT_TIMEOUT_S) -> dict:
    """Run ONE SQL statement on a fresh read-only DB. Never raises.

    Returns {"ok": bool, "rows": list[list], "columns": list[str], "error": str | None}.
    error is "empty_sql", "timeout" or "<ExceptionType>: <message>".
    """
    if sql is None or not str(sql).strip():
        return {"ok": False, "rows": [], "columns": [], "error": "empty_sql"}
    conn = None
    try:
        conn = open_db(db_seed)
        deadline = time.monotonic() + timeout_s
        conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 1000)
        cur = conn.execute(sql)  # sqlite3 refuses more than one statement here
        rows = [list(r) for r in cur.fetchall()]
        cols = [d[0] for d in (cur.description or [])]
        return {"ok": True, "rows": rows, "columns": cols, "error": None}
    except sqlite3.OperationalError as e:
        msg = "timeout" if "interrupted" in str(e).lower() else f"OperationalError: {e}"
        return {"ok": False, "rows": [], "columns": [], "error": msg}
    except Exception as e:  # noqa: BLE001 - env must never crash on model output
        return {"ok": False, "rows": [], "columns": [], "error": f"{type(e).__name__}: {e}"}
    finally:
        if conn is not None:
            conn.close()


# ---------------------------------------------------------------------- templates

@dataclass(frozen=True)
class Template:
    name: str
    level: int                              # 1 filter, 2 aggregate, 3 join
    make: Callable[[random.Random], dict]   # rng -> {"question", "ref_sql", "order_matters", ...}


def _t(name, level):
    def deco(fn):
        TEMPLATES.append(Template(name, level, fn))
        return fn
    return deco


TEMPLATES: list[Template] = []

# Level 1 · simple filters (WHERE, ORDER BY ... LIMIT)


@_t("l1_products_cat_price", 1)
def _(rng):
    cat, t = rng.choice(CATEGORIES), rng.choice([20, 50, 100, 150, 200, 300])
    return dict(
        question=f"List the name and price of every product in category '{cat}' "
                 f"whose price is greater than {t}. Return columns: name, price (any order).",
        ref_sql=f"SELECT name, price FROM products WHERE category = '{cat}' AND price > {t}",
        order_matters=False)


@_t("l1_top_expensive", 1)
def _(rng):
    n = rng.randint(2, 5)
    return dict(
        question=f"Show the {n} most expensive products, from most to least expensive. "
                 f"Return columns: name, price.",
        ref_sql=f"SELECT name, price FROM products ORDER BY price DESC LIMIT {n}",
        order_matters=True)


@_t("l1_customers_city", 1)
def _(rng):
    city = rng.choice(CITIES)
    return dict(
        question=f"List the names of customers who live in '{city}', sorted alphabetically "
                 f"(A to Z). Return column: name.",
        ref_sql=f"SELECT name FROM customers WHERE city = '{city}' ORDER BY name",
        order_matters=True)


@_t("l1_orders_status_qty", 1)
def _(rng):
    status, q = rng.choice(STATUSES), rng.randint(2, 4)
    return dict(
        question=f"List the ids of orders with status '{status}' and quantity of at least {q}. "
                 f"Return column: id (any order).",
        ref_sql=f"SELECT id FROM orders WHERE status = '{status}' AND quantity >= {q}",
        order_matters=False)


@_t("l1_customers_since", 1)
def _(rng):
    year = rng.randint(2020, 2023)
    return dict(
        question=f"List the name and city of customers who signed up in {year} or later. "
                 f"Return columns: name, city (any order).",
        ref_sql=f"SELECT name, city FROM customers WHERE signup_year >= {year}",
        order_matters=False)


# Level 2 · aggregates (COUNT, SUM, AVG, GROUP BY, HAVING)


@_t("l2_count_per_city", 2)
def _(rng):
    return dict(
        question="For each city, count how many customers live there. "
                 "Return columns: city, num_customers (any order).",
        ref_sql="SELECT city, COUNT(*) AS num_customers FROM customers GROUP BY city",
        order_matters=False)


@_t("l2_avg_price_cat", 2)
def _(rng):
    return dict(
        question="For each product category, compute the average product price rounded to "
                 "2 decimal places. Return columns: category, avg_price (any order).",
        ref_sql="SELECT category, ROUND(AVG(price), 2) AS avg_price FROM products GROUP BY category",
        order_matters=False)


@_t("l2_cities_having", 2)
def _(rng):
    k = rng.randint(3, 5)
    return dict(
        question=f"Which cities have at least {k} customers? "
                 f"Return columns: city, num_customers (any order).",
        ref_sql=f"SELECT city, COUNT(*) AS num_customers FROM customers GROUP BY city "
                f"HAVING COUNT(*) >= {k}",
        order_matters=False)


@_t("l2_qty_per_status", 2)
def _(rng):
    return dict(
        question="For each order status, compute the total quantity of items ordered. "
                 "Return columns: status, total_quantity (any order).",
        ref_sql="SELECT status, SUM(quantity) AS total_quantity FROM orders GROUP BY status",
        order_matters=False)


@_t("l2_count_status_month", 2)
def _(rng):
    status = rng.choice(STATUSES)
    half, lo, hi = rng.choice([("first", "2024-01-01", "2024-07-01"),
                               ("second", "2024-07-01", "2025-01-01")])
    return dict(
        question=f"How many orders with status '{status}' were placed in the {half} half "
                 f"of 2024 (order_date from {lo} inclusive to {hi} exclusive)? "
                 f"Return one column: num_orders.",
        ref_sql=f"SELECT COUNT(*) AS num_orders FROM orders WHERE status = '{status}' "
                f"AND order_date >= '{lo}' AND order_date < '{hi}'",
        order_matters=False, positive_scalar=True)


# Level 3 · JOIN 2-3 tables


@_t("l3_customers_bought_cat", 3)
def _(rng):
    cat = rng.choice(CATEGORIES)
    return dict(
        question=f"List the distinct names of customers who placed at least one order for a "
                 f"product in category '{cat}'. Return column: name (any order, no duplicates).",
        ref_sql="SELECT DISTINCT c.name FROM customers c "
                "JOIN orders o ON o.customer_id = c.id "
                "JOIN products p ON p.id = o.product_id "
                f"WHERE p.category = '{cat}'",
        order_matters=False)


@_t("l3_revenue_per_city", 3)
def _(rng):
    return dict(
        question="Compute the total revenue (quantity * product price) for each customer city, "
                 "excluding orders with status 'cancelled', rounded to 2 decimal places. "
                 "Only include cities that have such orders. "
                 "Return columns: city, revenue (any order).",
        ref_sql="SELECT c.city, ROUND(SUM(o.quantity * p.price), 2) AS revenue "
                "FROM orders o JOIN customers c ON c.id = o.customer_id "
                "JOIN products p ON p.id = o.product_id "
                "WHERE o.status <> 'cancelled' GROUP BY c.city",
        order_matters=False)


@_t("l3_customers_min_orders", 3)
def _(rng):
    k = rng.randint(2, 3)
    return dict(
        question=f"Find customers who placed at least {k} orders (any status). "
                 f"Return columns: name, num_orders (any order).",
        ref_sql="SELECT c.name, COUNT(*) AS num_orders FROM customers c "
                "JOIN orders o ON o.customer_id = c.id "
                f"GROUP BY c.id, c.name HAVING COUNT(*) >= {k}",
        order_matters=False)


@_t("l3_top_spenders", 3)
def _(rng):
    n = rng.randint(2, 4)
    base = ("SELECT c.name, ROUND(SUM(o.quantity * p.price), 2) AS total_spent "
            "FROM customers c JOIN orders o ON o.customer_id = c.id "
            "JOIN products p ON p.id = o.product_id "
            "GROUP BY c.id, c.name ORDER BY total_spent DESC")
    return dict(
        question=f"Find the {n} customers who spent the most in total (sum of quantity * price "
                 f"over all their orders, any status), highest first. Round total to 2 decimals. "
                 f"Return columns: name, total_spent.",
        ref_sql=f"{base} LIMIT {n}",
        order_matters=True, tie_sql=base, limit=n, order_col=1)


@_t("l3_category_cancelled", 3)
def _(rng):
    status = rng.choice(STATUSES)
    return dict(
        question=f"For each product category, count the orders with status '{status}' for "
                 f"products in that category. Only include categories with at least one such "
                 f"order. Return columns: category, num_orders (any order).",
        ref_sql="SELECT p.category, COUNT(*) AS num_orders FROM orders o "
                "JOIN products p ON p.id = o.product_id "
                f"WHERE o.status = '{status}' GROUP BY p.category",
        order_matters=False)


TEMPLATES_BY_LEVEL: dict[int, list[Template]] = {
    lvl: [t for t in TEMPLATES if t.level == lvl] for lvl in (1, 2, 3)
}
TEMPLATE_BY_NAME: dict[str, Template] = {t.name: t for t in TEMPLATES}


def _multiset(rows):
    return sorted(repr(r) for r in rows)


def validate(spec: dict, seed: int) -> str | None:
    """Return None if the task instance is usable, else a short reason.

    Rules (checked on BOTH snapshots): ref_sql runs, is non-empty, a COUNT answer is > 0,
    no tie at the ORDER BY/LIMIT cut-off, and the answer differs between A and B
    (so hardcoding snapshot-A results can never pass on B).
    """
    results = []
    for db_seed in (seed, seed + SNAPSHOT_B_OFFSET):
        res = run_sql(db_seed, spec["ref_sql"])
        if not res["ok"]:
            return f"ref_sql error: {res['error']}"
        if not res["rows"]:
            return "empty result"
        if spec.get("positive_scalar") and not res["rows"][0][0]:
            return "zero count"
        if spec.get("tie_sql"):
            full = run_sql(db_seed, spec["tie_sql"])["rows"]
            n, col = spec["limit"], spec["order_col"]
            if len(full) < n:
                return "fewer rows than LIMIT"
            if len(full) > n and full[n - 1][col] == full[n][col]:
                return "tie at LIMIT cut-off"
            vals = [r[col] for r in full[:n]]
            if len(set(vals)) != len(vals):
                return "tie inside ordered result"
        results.append(res["rows"])
    if _multiset(results[0]) == _multiset(results[1]):
        return "same answer on A and B"
    return None
