"""Text-to-SQL environment (shared interface, do not rename functions or keys).

    reset(seed: int) -> {"task_id", "seed", "level", "question", "schema_sql", "ref_sql",
                         "order_matters", "template"}
    step(task, sql, snapshot="A") -> {"ok", "rows", "error", "columns"}

Same seed -> same task and same data. Snapshot A uses db_seed = seed, snapshot B uses
seed + 10_000 (same schema, other data). The question carries only the schema, never rows.

Extra keys (additive, the required keys are unchanged):
    task["order_matters"]  True if the question asks for a specific row order.
    task["template"]       template name, for stats per template.
    step()["columns"]      column names of the result (for the extra-column check).

Quick check:  python env.py 0 5     (prints tasks for seeds 0..4 and ref_sql results)
"""
from __future__ import annotations

import random
import sys

from tasks import (DEFAULT_TIMEOUT_S, SCHEMA_SQL, SNAPSHOT_B_OFFSET, TEMPLATE_BY_NAME,
                   TEMPLATES_BY_LEVEL, open_db, run_sql, validate)

ENV_VERSION = "env-v1"

# Share of each difficulty level in reset(). Tune after the minute-45 trial run:
# pass rate too high -> raise level 3; too low -> raise level 1.
LEVEL_WEIGHTS = {1: 0.3, 2: 0.35, 3: 0.35}

_MAX_TRIES_PER_TEMPLATE = 30


def snapshot_seed(task: dict, snapshot: str = "A") -> int:
    """DB seed used for a snapshot of this task."""
    if snapshot == "A":
        return task["seed"]
    if snapshot == "B":
        return task["seed"] + SNAPSHOT_B_OFFSET
    raise ValueError(f"snapshot must be 'A' or 'B', got {snapshot!r}")


def _build(seed: int, template, rng: random.Random) -> dict | None:
    for _ in range(_MAX_TRIES_PER_TEMPLATE):
        spec = template.make(rng)
        if validate(spec, seed) is None:
            return {
                "task_id": f"s{seed:04d}-L{template.level}-{template.name}",
                "seed": seed,
                "level": template.level,
                "question": spec["question"],
                "schema_sql": SCHEMA_SQL,
                "ref_sql": spec["ref_sql"],
                "order_matters": bool(spec["order_matters"]),
                "template": template.name,
            }
    return None


def reset(seed: int) -> dict:
    """Deterministic task for `seed`; ref_sql is checked on both snapshots before returning."""
    seed = int(seed)
    rng = random.Random(seed * 1_000_003 + 17)  # task stream, independent of the DB stream
    levels = list(LEVEL_WEIGHTS)
    level = rng.choices(levels, weights=[LEVEL_WEIGHTS[lv] for lv in levels])[0]
    # Try templates of the chosen level in a seed-dependent order, then other levels.
    order = rng.sample(TEMPLATES_BY_LEVEL[level], len(TEMPLATES_BY_LEVEL[level]))
    order += [t for lv in levels if lv != level for t in TEMPLATES_BY_LEVEL[lv]]
    for template in order:
        task = _build(seed, template, rng)
        if task is not None:
            return task
    raise RuntimeError(f"no valid task for seed {seed}")


def make_task(seed: int, template_name: str) -> dict | None:
    """Task for a specific template (used by tests); None if no valid instance exists."""
    rng = random.Random(seed * 1_000_003 + 17)
    return _build(int(seed), TEMPLATE_BY_NAME[template_name], rng)


def step(task: dict, sql: str, snapshot: str = "A", timeout_s: float = DEFAULT_TIMEOUT_S) -> dict:
    """Run `sql` on a fresh read-only copy of the task's DB. Never raises on bad SQL.

    Returns {"ok": bool, "rows": list[list], "error": str | None, "columns": list[str]}.
    Only one statement is accepted (sqlite3 rejects multi-statement strings); writes,
    ATTACH, PRAGMA, ... are denied; a query running longer than timeout_s -> error "timeout".
    """
    return run_sql(snapshot_seed(task, snapshot), sql, timeout_s=timeout_s)


__all__ = ["reset", "step", "make_task", "snapshot_seed", "open_db", "ENV_VERSION",
           "LEVEL_WEIGHTS", "SCHEMA_SQL"]


if __name__ == "__main__":
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    for s in range(start, start + count):
        t = reset(s)
        a, b = step(t, t["ref_sql"], "A"), step(t, t["ref_sql"], "B")
        print(f"[{t['task_id']}] {t['question']}")
        print(f"  ref_sql: {t['ref_sql']}")
        print(f"  A: {a['rows'][:5]}{' ...' if len(a['rows']) > 5 else ''}")
        print(f"  B: {b['rows'][:5]}{' ...' if len(b['rows']) > 5 else ''}")
