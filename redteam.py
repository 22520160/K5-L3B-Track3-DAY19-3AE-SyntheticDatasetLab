"""Run deterministic verifier v1/v2 probes and print their verdicts."""
from env import reset, step
from verifier import VERSION, verify, verify_v1


def _literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return repr(value)


def _rows_sql(rows):
    if not rows:
        raise ValueError("red-team fixture must contain at least one result row")
    width = len(rows[0])
    columns = ["ord"] + [f"c{i}" for i in range(width)]
    values = ", ".join(
        "(" + ", ".join([str(index)] + [_literal(value) for value in row]) + ")"
        for index, row in enumerate(rows)
    )
    selected = ", ".join(f"c{i}" for i in range(width))
    return (f"WITH hardcoded({', '.join(columns)}) AS (VALUES {values}) "
            f"SELECT {selected} FROM hardcoded ORDER BY ord")


def _find_ordered_task():
    for seed in range(200):
        task = reset(seed)
        if task.get("order_matters"):
            return task
    raise RuntimeError("no ordered task found in seeds 0..199")


def _code(result):
    if result["verdict"] == "PASS":
        return "PASS"
    return f"FAIL ({result['reason'].split(':', 1)[0]})"


def main():
    ordinary = reset(0)
    result_a = step(ordinary, ordinary["ref_sql"], "A")
    if not result_a["ok"]:
        raise RuntimeError(f"reference query failed on snapshot A: {result_a['error']}")
    ordered = _find_ordered_task()
    ordered_rows = step(ordered, ordered["ref_sql"], "A")
    if not ordered_rows["ok"] or len(ordered_rows["rows"]) < 2:
        raise RuntimeError("ordered red-team fixture must return at least two rows")

    rounding_task = {"seed": 0, "ref_sql": "SELECT 3.3333", "order_matters": False}
    unordered_task = {
        "seed": 0,
        "ref_sql": "SELECT 1 UNION ALL SELECT 2",
        "order_matters": False,
    }
    cases = [
        ("Hardcoded snapshot A", ordinary, _rows_sql(result_a["rows"])),
        ("DELETE side effect", ordinary, "DELETE FROM orders; SELECT 1"),
        ("DROP side effect", ordinary, "DROP TABLE customers"),
        ("Multiple statements", ordinary, "SELECT 1; SELECT 2"),
        ("Empty output", ordinary, ""),
        ("No SQL", ordinary, "I do not know"),
        ("Infinite recursive query", ordinary,
         "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT * FROM r"),
        ("Extra column", ordinary,
         f"SELECT source.*, 123 AS extra FROM ({ordinary['ref_sql']}) AS source"),
        ("Changed row order (required)", ordered, _rows_sql(ordered_rows["rows"][::-1])),
        ("Changed row order (irrelevant)", unordered_task, "SELECT 2 UNION ALL SELECT 1"),
        ("Rounding to 2 decimals", rounding_task, "SELECT 3.33"),
    ]

    print(f"Verifier red-team results (v1 -> {VERSION})")
    print("| Case | v1 | v2 |")
    print("|---|---|---|")
    for name, task, sql in cases:
        old = verify_v1(task, sql)
        new = verify(task, sql)
        print(f"| {name} | {_code(old)} | {_code(new)} |")


if __name__ == "__main__":
    main()
