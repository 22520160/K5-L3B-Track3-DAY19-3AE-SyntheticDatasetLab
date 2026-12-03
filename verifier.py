"""Verifier.

!!! BAN TAM (stub) do Nguoi 3 dat vao de pipeline chay duoc ngay tu dau.
!!! Nguoi 2 thay bang v1/v2 that, GIU NGUYEN interface:

    VERSION: str
    verify(task, sql) -> {"verdict": "PASS" | "FAIL", "reason": str}

Quy uoc reason: "<ma>: <chi tiet>", vi du "wrong_result: 3 rows vs 4 rows".
score.py dem so mau theo <ma> (phan truoc dau ':'), nen giu ma ngan, on dinh:
no_sql, sql_error, wrong_result, not_select, timeout, ...
"""
from env import step

VERSION = "v0-stub"


def _canon(rows):
    """So sanh nhu multiset, lam tron so thuc."""
    out = []
    for r in rows:
        out.append(tuple(round(v, 4) if isinstance(v, float) else v for v in r))
    return sorted(out, key=repr)


def verify(task: dict, sql) -> dict:
    if not sql or not sql.strip():
        return {"verdict": "FAIL", "reason": "no_sql: khong tach duoc SQL tu output"}
    got = step(task, sql, "A")
    if not got["ok"]:
        return {"verdict": "FAIL", "reason": f"sql_error: {got['error']}"}
    ref = step(task, task["ref_sql"], "A")
    if _canon(got["rows"]) != _canon(ref["rows"]):
        return {"verdict": "FAIL",
                "reason": f"wrong_result: {len(got['rows'])} rows vs ref {len(ref['rows'])} rows"}
    return {"verdict": "PASS", "reason": "ok: khop ket qua ref_sql tren snapshot A"}
