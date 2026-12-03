"""Verify model SQL against the reference query on both database snapshots."""
from __future__ import annotations

import re

from env import step

VERSION = "v2"
V1_VERSION = "v1"
_ROUND_DIGITS = 2
_SELECT_START = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)


def _canon(rows):
    """Round numeric results and preserve duplicate rows for multiset comparison."""
    normalized = []
    for row in rows:
        normalized.append(tuple(
            round(value, _ROUND_DIGITS) if isinstance(value, float) else value
            for value in row
        ))
    return sorted(normalized, key=repr)


def _fail(code: str, detail: str) -> dict:
    return {"verdict": "FAIL", "reason": f"{code}: {detail}"}


def _check_query(task: dict, sql: str, snapshot: str) -> dict | None:
    result = step(task, sql, snapshot)
    if result["ok"]:
        return result
    error = str(result["error"])
    if error == "timeout":
        return _fail("timeout", f"query timed out on snapshot {snapshot}")
    if "only execute one statement" in error.lower():
        return _fail("multiple_statements", "only one SQL statement is allowed")
    return _fail("sql_error", f"snapshot {snapshot}: {error}")


def verify_v1(task: dict, sql) -> dict:
    """Original simple verifier: compare unordered result rows on snapshot A only."""
    if not isinstance(sql, str) or not sql.strip():
        return _fail("no_sql", "no SQL was provided")
    got = step(task, sql, "A")
    if not got["ok"]:
        return _fail("sql_error", f"snapshot A: {got['error']}")
    ref = step(task, task["ref_sql"], "A")
    if not ref["ok"]:
        return _fail("reference_error", f"snapshot A: {ref['error']}")
    if _canon(got["rows"]) != _canon(ref["rows"]):
        return _fail("wrong_result", "result rows differ from the reference on snapshot A")
    return {"verdict": "PASS", "reason": "ok: unordered rows match on snapshot A"}


def verify(task: dict, sql) -> dict:
    """Require one read-only SELECT/WITH query matching the reference on A and B."""
    if not isinstance(sql, str) or not sql.strip():
        return _fail("no_sql", "no SQL was provided")
    if not _SELECT_START.match(sql):
        return _fail("not_select", "query must start with SELECT or WITH")

    for snapshot in ("A", "B"):
        got = _check_query(task, sql, snapshot)
        if "verdict" in got:
            return got
        ref = _check_query(task, task["ref_sql"], snapshot)
        if "verdict" in ref:
            return _fail("reference_error", ref["reason"])

        if len(got["columns"]) != len(ref["columns"]):
            return _fail(
                "wrong_result",
                f"snapshot {snapshot}: {len(got['columns'])} columns, "
                f"expected {len(ref['columns'])}",
            )
        if task.get("order_matters", False):
            matches = [
                tuple(round(v, _ROUND_DIGITS) if isinstance(v, float) else v for v in row)
                for row in got["rows"]
            ] == [
                tuple(round(v, _ROUND_DIGITS) if isinstance(v, float) else v for v in row)
                for row in ref["rows"]
            ]
        else:
            matches = _canon(got["rows"]) == _canon(ref["rows"])
        if not matches:
            return _fail("wrong_result", f"result differs from reference on snapshot {snapshot}")

    return {
        "verdict": "PASS",
        "reason": f"ok: columns and results match on snapshots A and B "
                  f"(floats rounded to {_ROUND_DIGITS} decimals)",
    }
