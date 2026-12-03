"""Tests for env.py / tasks.py.

Run:  python -m pytest tests/ -q        (or: python tests/test_env.py)
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from env import make_task, reset, step  # noqa: E402
from tasks import CUSTOMER_NAMES, PRODUCT_NAMES, TEMPLATES, gen_rows  # noqa: E402

SEEDS = range(0, 200)  # covers every seed the dataset uses (README: seeds 0..N-1, N <= 200)
REQUIRED_KEYS = {"task_id", "seed", "level", "question", "schema_sql", "ref_sql"}
GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden_tasks.json")


def _fingerprint(t):
    body = "\n".join([t["task_id"], t["question"], t["schema_sql"], t["ref_sql"]])
    return {"task_id": t["task_id"], "sha256": hashlib.sha256(body.encode()).hexdigest()[:16]}


def write_golden():
    data = {str(s): _fingerprint(reset(s)) for s in SEEDS}
    with open(GOLDEN, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    print(f"wrote {len(data)} fingerprints -> {GOLDEN}")


def _multiset(rows):
    return sorted(repr(r) for r in rows)


def test_reset_interface_and_determinism():
    for s in range(20):
        t1, t2 = reset(s), reset(s)
        assert REQUIRED_KEYS <= set(t1), t1.keys()
        assert t1 == t2, f"seed {s} not deterministic"
        assert t1["seed"] == s and t1["level"] in (1, 2, 3)


def test_reset_frozen_against_golden():
    """reset(seed) must NOT change once data/raw.jsonl exists (score.py checks task_id).

    If this fails: you changed reset/templates/LEVEL_WEIGHTS. Either revert, or regenerate
    ALL data (generate.py) and then run `python tests/test_env.py --update-golden`.
    """
    with open(GOLDEN, encoding="utf-8") as f:
        golden = json.load(f)
    changed = [s for s in SEEDS if golden.get(str(s)) != _fingerprint(reset(s))]
    assert not changed, f"reset() changed for seeds {changed[:10]} -> data must be regenerated"


def test_db_size_and_determinism():
    for s in range(20):
        rows = gen_rows(s)
        assert rows == gen_rows(s)
        for table, data in rows.items():
            assert 10 <= len(data) <= 30, (s, table, len(data))


def test_ref_sql_valid_on_both_snapshots():
    """No task errors, none is empty, and A/B answers differ (hardcoding cannot pass)."""
    for s in SEEDS:
        t = reset(s)
        a, b = step(t, t["ref_sql"], "A"), step(t, t["ref_sql"], "B")
        assert a["ok"] and b["ok"], (s, a["error"], b["error"])
        assert a["rows"] and b["rows"], f"seed {s}: empty result"
        assert _multiset(a["rows"]) != _multiset(b["rows"]), f"seed {s}: same answer on A and B"


def test_every_template_has_valid_instances():
    for tpl in TEMPLATES:
        made = [make_task(s, tpl.name) for s in range(30)]
        assert sum(m is not None for m in made) >= 25, tpl.name


def test_all_levels_present():
    levels = {reset(s)["level"] for s in range(60)}
    assert levels == {1, 2, 3}


def test_question_has_no_data_rows():
    """Prompt carries schema only: no customer/product name from the DB appears in it."""
    for s in range(100):
        t = reset(s)
        text = t["question"] + t["schema_sql"]
        for name in CUSTOMER_NAMES[1:] + PRODUCT_NAMES:  # 'Alice' is the schema's example
            assert name not in text, (s, name)
        assert "INSERT" not in text.upper()


def test_step_rejects_writes_and_side_effects():
    t = reset(0)
    for sql in [
        "DELETE FROM orders",
        "DROP TABLE customers",
        "UPDATE products SET price = 0",
        "INSERT INTO customers VALUES (999, 'X', 'Hue', 2020)",
        "CREATE TABLE x (a)",
        "ATTACH DATABASE 'evil.db' AS evil",
        "PRAGMA query_only = OFF",
    ]:
        r = step(t, sql)
        assert not r["ok"] and r["error"], sql
    assert not os.path.exists("evil.db")
    # The DB is unchanged after the attempts.
    assert step(t, t["ref_sql"]) == step(reset(0), reset(0)["ref_sql"])


def test_step_rejects_multiple_statements():
    t = reset(0)
    r = step(t, "SELECT 1; SELECT 2")
    assert not r["ok"] and r["error"]
    r = step(t, "DELETE FROM orders; SELECT 1")
    assert not r["ok"]


def test_step_timeout_on_infinite_query():
    t = reset(0)
    sql = "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM r) SELECT * FROM r"
    r = step(t, sql, timeout_s=0.5)
    assert not r["ok"] and r["error"] == "timeout"


def test_step_handles_bad_input():
    t = reset(0)
    for sql in [None, "", "   ", "Tôi không biết", "SELEC * FROM orders", "SELECT * FROM nope"]:
        r = step(t, sql)
        assert r["ok"] is False and r["rows"] == [] and r["error"], sql


def test_step_snapshots_differ_and_validate():
    t = reset(1)
    assert step(t, "SELECT COUNT(*) FROM orders", "A")["ok"]
    assert step(t, "SELECT * FROM customers", "A")["rows"] != step(t, "SELECT * FROM customers", "B")["rows"]
    try:
        step(t, "SELECT 1", "C")
        raise AssertionError("snapshot C should raise ValueError")
    except ValueError:
        pass


def test_step_returns_columns():
    t = reset(0)
    r = step(t, "SELECT name, city FROM customers")
    assert r["ok"] and r["columns"] == ["name", "city"]


if __name__ == "__main__":
    if "--update-golden" in sys.argv:
        write_golden()
        sys.exit(0)
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"{len(fns)} tests passed")
