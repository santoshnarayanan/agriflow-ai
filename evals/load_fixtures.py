"""Loads the fixed data the evaluation cases expect: the Green Valley farm, its fields and crop,
and the "Wheat facts" document.

Run once per database: python -m evals.load_fixtures
It skips anything already present, so running it again changes nothing.

Every value here is synthetic test data, written so the cases can be checked exactly. The wheat
text is NOT agronomic advice. The soil report fixture is built separately by evals/pdf_fixture.py.
"""

from datetime import date

from agriflow.db.session import get_session_factory
from agriflow.domain.farm import Farm
from agriflow.domain.field import Field
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.repositories.knowledge_repository import KnowledgeRepository
from agriflow.services.crop_service import CropService
from agriflow.services.knowledge_service import KnowledgeService
from evals.pdf_fixture import make_pdf

FARM_NAME = "Green Valley"
WHEAT_TITLE = "Wheat facts"
FIELDS = [
    # (name, area in hectares, soil type). Areas sum to 12.5 ha, which the cases check.
    ("Plot A", 7.5, "loam"),
    ("Plot B", 5.0, "clay"),
]
WHEAT_SOWN_ON = date(2026, 11, 10)

WHEAT_PAGES = [
    "Wheat facts. Evaluation fixture: synthetic text for tests, not agronomic advice.",
    "Sowing: sow winter wheat in autumn, when the soil has cooled and is moist.",
    "Varieties: choose a variety suited to your region and to local disease risk.",
    "Weeds: scout fields two to three weeks after emergence and treat early.",
    "Stand: an adequate stand is 25 plants per sq ft. Thin stand: 40 to 50 kg N per ha. Soil test first.",
    "Before applying fertilizer to wheat, do a soil test and follow its recommendation.",
]


def load() -> list[str]:
    """Create whatever is missing. Returns a line per step, for the printed summary."""
    report: list[str] = []
    with get_session_factory()() as session:
        farm_repo = FarmRepository(session)
        field_repo = FieldRepository(session)
        crop_repo = CropRepository(session)
        knowledge_repo = KnowledgeRepository(session)
        crops = CropService(field_repo, crop_repo)
        knowledge = KnowledgeService(knowledge_repo)

        farm = next((f for f in farm_repo.list() if f.name == FARM_NAME), None)
        if farm is None:
            farm = farm_repo.add(Farm(name=FARM_NAME, region="Evaluation fixture"))
            report.append(f"created farm {FARM_NAME!r}")
        else:
            report.append(f"farm {FARM_NAME!r} already present")

        existing = {f.name: f for f in field_repo.list_for_farm(farm.id)}
        for name, area, soil in FIELDS:
            if name in existing:
                report.append(f"field {name!r} already present")
                continue
            field = field_repo.add(Field(farm_id=farm.id, name=name, area_ha=area, soil_type=soil))
            report.append(f"created field {name!r} ({area} ha, {soil})")
            if name == "Plot A":
                crops.plant(field.id, "Wheat", variety="Evaluation variety", sown_on=WHEAT_SOWN_ON)
                report.append("planted Wheat on Plot A, sown 2026-11-10")

        if any(d.title == WHEAT_TITLE for d in knowledge.list_documents()):
            report.append(f"document {WHEAT_TITLE!r} already present")
        else:
            summary = knowledge.add_document(make_pdf(WHEAT_PAGES), WHEAT_TITLE)
            report.append(f"uploaded {WHEAT_TITLE!r}: {summary.pages} pages, {summary.passages} passages")
    return report


def main() -> None:
    for line in load():
        print(line)


if __name__ == "__main__":
    main()
