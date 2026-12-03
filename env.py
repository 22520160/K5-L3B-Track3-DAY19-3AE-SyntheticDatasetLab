"""Environment: Text-to-SQL tren SQLite nho.

!!! BAN TAM (stub) do Nguoi 3 dat vao de pipeline chay duoc ngay tu dau.
!!! Nguoi 1 thay toan bo file nay bang ban that, GIU NGUYEN interface:

    reset(seed) -> {"task_id", "seed", "level", "question", "schema_sql", "ref_sql"}
    step(task, sql, snapshot="A") -> {"ok": bool, "rows": list, "error": str | None}

Snapshot "A" va "B": cung schema, khac du lieu (de verifier bat model hardcode ket qua).
"""
import random
import sqlite3

SCHEMA_SQL = """\
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, city TEXT);
CREATE TABLE products  (id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL);
CREATE TABLE orders    (id INTEGER PRIMARY KEY, customer_id INTEGER, product_id INTEGER,
                        quantity INTEGER, order_date TEXT);"""

_CITIES = ["Hanoi", "Da Nang", "Hue", "Can Tho", "Hai Phong"]
_CATEGORIES = ["book", "food", "toy", "tool"]

# 3 task viet tay (stub). Nguoi 1 thay bang template sinh theo seed.
_TASKS = [
    (1, "How many customers live in Hanoi?",
     "SELECT COUNT(*) FROM customers WHERE city = 'Hanoi'"),
    (2, "For each product category, what is the average product price? "
        "Return category and average price.",
     "SELECT category, AVG(price) FROM products GROUP BY category"),
    (3, "What is the total quantity ordered by customers living in Hue?",
     "SELECT SUM(o.quantity) FROM orders o JOIN customers c ON o.customer_id = c.id "
     "WHERE c.city = 'Hue'"),
]


def reset(seed: int) -> dict:
    level, question, ref_sql = _TASKS[seed % len(_TASKS)]
    return {
        "task_id": f"t{seed:04d}",
        "seed": seed,
        "level": level,
        "question": question,
        "schema_sql": SCHEMA_SQL,
        "ref_sql": ref_sql,
    }


def _build_db(seed: int, snapshot: str) -> sqlite3.Connection:
    """DB moi trong bo nho cho moi lan goi: side effect khong song sot qua lan sau."""
    rng = random.Random(seed if snapshot == "A" else seed + 10_000)
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA_SQL)
    for i in range(1, rng.randint(10, 20) + 1):
        conn.execute("INSERT INTO customers VALUES (?,?,?)",
                     (i, f"customer_{i}", rng.choice(_CITIES)))
    n_cust = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    for i in range(1, rng.randint(8, 15) + 1):
        conn.execute("INSERT INTO products VALUES (?,?,?,?)",
                     (i, f"product_{i}", rng.choice(_CATEGORIES), round(rng.uniform(1, 100), 2)))
    n_prod = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    for i in range(1, rng.randint(20, 40) + 1):
        conn.execute("INSERT INTO orders VALUES (?,?,?,?,?)",
                     (i, rng.randint(1, n_cust), rng.randint(1, n_prod), rng.randint(1, 5),
                      f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"))
    conn.commit()
    return conn


def step(task: dict, sql: str, snapshot: str = "A") -> dict:
    conn = _build_db(task["seed"], snapshot)
    try:
        rows = [tuple(r) for r in conn.execute(sql).fetchall()]
        return {"ok": True, "rows": rows, "error": None}
    except Exception as e:  # moi loi deu tra ve, khong nem ra ngoai
        return {"ok": False, "rows": [], "error": f"{type(e).__name__}: {e}"}
    finally:
        conn.close()
