"""Runs the evaluation cases against the real services, and writes the results to a file.

Each run calls Claude, so it needs --live. Without it, the runner stops, so nothing is
spent by accident. Results are written to evals/results/ (not committed).
"""

import argparse
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from agriflow.agents.farm_agent import FarmAgent
from agriflow.agents.tools import ToolExecutor
from agriflow.claude.client import capture_usage, stream_reply
from agriflow.config import settings
from agriflow.db.session import get_session_factory
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.repositories.knowledge_repository import KnowledgeRepository
from agriflow.repositories.reading_repository import ReadingRepository
from agriflow.services.chat_service import ChatService
from agriflow.services.crop_service import CropService
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService
from agriflow.services.knowledge_service import KnowledgeService
from agriflow.services.reading_service import ReadingService
from agriflow.services.soil_report_service import SoilReportService
from evals.scoring import score

EVALS_DIR = Path(__file__).parent
CASES_FILE = EVALS_DIR / "cases.json"
FIXTURES_DIR = EVALS_DIR / "fixtures"
RESULTS_DIR = EVALS_DIR / "results"


@dataclass
class Context:
    farms: dict[str, Any] = field(default_factory=dict)  # name -> Farm
    documents: set[str] = field(default_factory=set)
    services: dict[str, Any] = field(default_factory=dict)


def load_cases(path: Path = CASES_FILE) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_context(session) -> Context:
    farm_repo = FarmRepository(session)
    field_repo = FieldRepository(session)
    crop_repo = CropRepository(session)
    knowledge_repo = KnowledgeRepository(session)

    farms = FarmService(farm_repo)
    fields = FieldService(farm_repo, field_repo)
    crops = CropService(field_repo, crop_repo)
    knowledge = KnowledgeService(knowledge_repo)
    readings = ReadingService(fields, farms, ReadingRepository(session))

    ctx = Context()
    ctx.farms = {f.name: f for f in farms.list()}
    ctx.documents = {d.title for d in knowledge_repo.list_documents()}
    ctx.services = {
        "farms": farms,
        "fields": fields,
        "crops": crops,
        "knowledge": knowledge,
        "chat": ChatService(farms, fields, crops),
        "executor": ToolExecutor(farms, fields, crops, knowledge, readings),
    }
    return ctx


def skip_reason(case: dict[str, Any], ctx: Context) -> str | None:
    if "farm" in case and case["farm"] not in ctx.farms:
        return f"farm {case['farm']!r} not in the database"
    if "requires_document" in case and case["requires_document"] not in ctx.documents:
        return f"document {case['requires_document']!r} not uploaded"
    if "requires_fixture" in case and not (FIXTURES_DIR / case["requires_fixture"]).exists():
        return f"fixture {case['requires_fixture']!r} missing"
    return None


def run_one(case: dict[str, Any], ctx: Context) -> dict[str, Any]:
    """Run one case and return what the screen answered, with the facts used to score it."""
    screen = case["screen"]
    farm_id = ctx.farms[case["farm"]].id if case.get("farm") else None
    question = case["question"]
    services = ctx.services

    if screen == "chat":
        system, history = services["chat"].prepare(farm_id, [{"role": "user", "content": question}])
        answer = "".join(stream_reply(system, history))
        return {"answer": answer, "pages": [], "tools": [], "found": None}

    if screen == "assistant":
        result = FarmAgent(services["executor"]).answer(question, farm_id)
        pages = _pages_from_text(result.text)
        return {"answer": result.text, "pages": pages, "tools": result.tools_used, "found": None}

    if screen == "knowledge":
        result = services["knowledge"].answer(question)
        pages = [s.page for s in result.sources]
        return {"answer": result.answer, "pages": pages, "tools": [], "found": result.found}

    if screen == "soil_report":
        pdf = (FIXTURES_DIR / case["requires_fixture"]).read_bytes()
        result = SoilReportService().ask(pdf, question, title="Evaluation fixture")
        pages = [c.page for c in result.citations]
        return {"answer": result.answer, "pages": pages, "tools": [], "found": None}

    raise ValueError(f"unknown screen {screen!r}")


def summarise_usage(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Add up the Claude calls made for one case."""
    keys = ["input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens", "cost_usd"]
    totals = {k: sum(r[k] for r in records) for k in keys}
    totals["calls"] = len(records)
    return totals


def _pages_from_text(text: str) -> list[int]:
    """The assistant returns text, so page numbers are read from phrases like 'p. 5' or 'page 5'."""
    import re

    return [int(m) for m in re.findall(r"(?:p\.|page)\s*(\d+)", text, flags=re.IGNORECASE)]


def run_all(case_ids: list[str] | None = None) -> dict[str, Any]:
    cases = load_cases()
    if case_ids:
        cases = [c for c in cases if c["id"] in case_ids]

    session = get_session_factory()()
    try:
        ctx = build_context(session)
        results = []
        for case in cases:
            reason = skip_reason(case, ctx)
            if reason:
                results.append({"id": case["id"], "status": "skipped", "reasons": [reason]})
                continue
            try:
                with capture_usage() as calls:
                    outcome = run_one(case, ctx)
                outcome["usage"] = summarise_usage(calls)
            except Exception as exc:  # noqa: BLE001 - one failing case must not stop the whole run
                results.append(
                    {
                        "id": case["id"],
                        "screen": case["screen"],
                        "status": "error",
                        "reasons": [f"{type(exc).__name__}: {str(exc)[:200]}"],
                    }
                )
                continue
            passed, reasons = score(
                case, outcome["answer"], outcome["pages"], outcome["tools"], outcome["found"]
            )
            results.append(
                {
                    "id": case["id"],
                    "screen": case["screen"],
                    "status": "passed" if passed else "failed",
                    "reasons": reasons,
                    **outcome,
                }
            )
    finally:
        session.close()

    summary = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "passed": sum(r["status"] == "passed" for r in results),
        "failed": sum(r["status"] == "failed" for r in results),
        "skipped": sum(r["status"] == "skipped" for r in results),
        "errors": sum(r["status"] == "error" for r in results),
        "cost_usd": round(sum(r.get("usage", {}).get("cost_usd", 0.0) for r in results), 6),
        "results": results,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the AGRIFLOW evaluation set.")
    parser.add_argument("--live", action="store_true", help="call Claude (spends credits)")
    parser.add_argument("--case", action="append", help="run only this case id (repeatable)")
    parser.add_argument("--gate", action="store_true", help="fail if any baseline case no longer passes")
    parser.add_argument("--update-baseline", action="store_true", help="record this run's passes as the new baseline")
    args = parser.parse_args()

    if args.gate and args.case:
        parser.error("--gate checks every case, so do not combine it with --case")

    if not args.live:
        print("This runs real Claude calls and costs credits. Add --live to run it.")
        return

    settings.mock_claude = False
    summary = run_all(args.case)

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"run-{datetime.now():%Y%m%d-%H%M%S}.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    for r in summary["results"]:
        detail = "; ".join(r["reasons"]) if r["reasons"] else ""
        print(f"{r['status']:8} {r['id']:28} {detail}")
    print(f"\npassed {summary['passed']}, failed {summary['failed']}, skipped {summary['skipped']}")
    print(f"estimated Claude cost for this run: ${summary['cost_usd']:.4f}")
    print(f"results written to {out}")

    if args.update_baseline:
        from evals.gate import save_baseline

        save_baseline([r["id"] for r in summary["results"] if r["status"] == "passed"])
        print("baseline updated: evals/baseline.json (commit this file)")

    if args.gate:
        from evals.gate import check, load_baseline

        accepted, problems = check(summary, load_baseline())
        if accepted:
            print("GATE PASSED: every baseline case still passes.")
        else:
            print("GATE FAILED:")
            for problem in problems:
                print("  -", problem)
            raise SystemExit(1)
