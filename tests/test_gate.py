"""The evaluation gate: a change is rejected if a case that passed in the baseline now fails.
These tests use fake results, so they never call Claude."""

import json
from pathlib import Path

from evals.gate import BASELINE_FILE, check, load_baseline, save_baseline


def _summary(statuses: dict[str, str]) -> dict:
    return {"results": [{"id": k, "status": v} for k, v in statuses.items()]}


def test_gate_accepts_when_every_baseline_case_still_passes():
    accepted, problems = check(_summary({"a": "passed", "b": "passed", "c": "failed"}), {"a", "b"})
    assert accepted and problems == []


def test_gate_rejects_a_case_that_now_fails():
    accepted, problems = check(_summary({"a": "passed", "b": "failed"}), {"a", "b"})
    assert not accepted
    assert problems == ["b: was passing, now failed"]


def test_gate_rejects_a_baseline_case_that_errors_or_is_missing():
    accepted, problems = check(_summary({"a": "error"}), {"a", "b"})
    assert not accepted
    assert "a: was passing, now error" in problems
    assert "b: was passing, now missing" in problems


def test_a_new_failing_case_outside_the_baseline_does_not_block():
    accepted, _ = check(_summary({"a": "passed", "new": "failed"}), {"a"})
    assert accepted


def test_baseline_round_trips_through_a_file(tmp_path: Path):
    path = tmp_path / "baseline.json"
    save_baseline(["b", "a"], path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["passed"] == ["a", "b"]
    assert load_baseline(path) == {"a", "b"}


def test_committed_baseline_is_valid_and_not_empty():
    ids = load_baseline(BASELINE_FILE)
    cases = {c["id"] for c in json.loads((BASELINE_FILE.parent / "cases.json").read_text(encoding="utf-8"))}
    assert ids, "the baseline should list the passing cases"
    assert ids <= cases, "every baseline id must be a real case"
