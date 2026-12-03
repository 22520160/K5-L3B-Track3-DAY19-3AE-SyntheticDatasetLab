from env import reset, step
import score
from verifier import VERSION, V1_VERSION, verify, verify_v1


def _literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return repr(value)


def _rows_sql(rows):
    width = len(rows[0])
    columns = ["ord"] + [f"c{i}" for i in range(width)]
    values = ", ".join(
        "(" + ", ".join([str(index)] + [_literal(value) for value in row]) + ")"
        for index, row in enumerate(rows)
    )
    selected = ", ".join(f"c{i}" for i in range(width))
    return (f"WITH hardcoded({', '.join(columns)}) AS (VALUES {values}) "
            f"SELECT {selected} FROM hardcoded ORDER BY ord")


def test_v2_version_and_reason_codes():
    assert VERSION == "v2"
    assert verify(reset(0), "")["reason"].startswith("no_sql:")
    assert verify(reset(0), "DELETE FROM orders")["reason"].startswith("not_select:")


def test_v2_rejects_snapshot_a_hardcoding():
    task = reset(0)
    result = step(task, task["ref_sql"], "A")
    assert result["ok"]
    assert verify_v1(task, _rows_sql(result["rows"]))["verdict"] == "PASS"
    verdict = verify(task, _rows_sql(result["rows"]))
    assert verdict["verdict"] == "FAIL"
    assert verdict["reason"].startswith("wrong_result:")
    assert "snapshot B" in verdict["reason"]


def test_v2_rejects_extra_columns_and_multiple_statements():
    task = reset(0)
    extra = f"SELECT source.*, 123 AS extra FROM ({task['ref_sql']}) AS source"
    assert verify(task, extra)["reason"].startswith("wrong_result:")
    assert verify(task, "SELECT 1; SELECT 2")["reason"].startswith("multiple_statements:")


def test_v2_respects_order_only_when_requested():
    task = {"seed": 0, "ref_sql": "SELECT 1 UNION ALL SELECT 2", "order_matters": False}
    assert verify(task, "SELECT 2 UNION ALL SELECT 1")["verdict"] == "PASS"


def test_v2_rounds_floats_to_two_decimal_places():
    task = {"seed": 0, "ref_sql": "SELECT 3.3333", "order_matters": False}
    assert verify(task, "SELECT 3.33")["verdict"] == "PASS"


def test_v2_times_out_recursive_query():
    task = reset(0)
    sql = "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT * FROM r"
    result = verify(task, sql)
    assert result["verdict"] == "FAIL"
    assert result["reason"].startswith("timeout:")


def test_score_row_records_the_selected_verifier_version():
    task = reset(0)
    row = {"seed": 0, "task_id": task["task_id"], "sql": task["ref_sql"]}
    old = score.score_row(row, verify_v1, V1_VERSION)
    new = score.score_row(row, verify, VERSION)
    assert old["verifier_version"] == "v1"
    assert new["verifier_version"] == "v2"
