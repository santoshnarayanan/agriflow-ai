"""The evaluation gate: a change is rejected if any case that passed in the baseline now fails.

The baseline (evals/baseline.json) is a list of case ids that passed in the last accepted run.
It is committed to Git, so every change is compared against the same reference.
"""

import json
from pathlib import Path
from typing import Any

BASELINE_FILE = Path(__file__).parent / "baseline.json"


def load_baseline(path: Path = BASELINE_FILE) -> set[str]:
    return set(json.loads(path.read_text(encoding="utf-8"))["passed"])


def save_baseline(passed_ids: list[str], path: Path = BASELINE_FILE) -> None:
    data = {"description": "Case ids that passed in the last accepted run.", "passed": sorted(passed_ids)}
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def check(summary: dict[str, Any], baseline: set[str]) -> tuple[bool, list[str]]:
    """Return (accepted, problems). A baseline case that is not 'passed' now is a regression."""
    status = {r["id"]: r["status"] for r in summary["results"]}
    problems = []
    for case_id in sorted(baseline):
        current = status.get(case_id, "missing")
        if current != "passed":
            problems.append(f"{case_id}: was passing, now {current}")
    return (not problems, problems)
