"""Run the nightly batch: python -m agriflow.batch submit | collect"""

import argparse

from agriflow.batch.recommendations import collect, submit
from agriflow.db.session import get_session_factory
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.crop_service import CropService
from agriflow.services.field_service import FieldService
from agriflow.services.recommendation_service import RecommendationService


def main() -> None:
    parser = argparse.ArgumentParser(description="Nightly field recommendations as a Message Batch.")
    parser.add_argument("step", choices=["submit", "collect"])
    args = parser.parse_args()

    if args.step == "submit":
        session = get_session_factory()()
        try:
            farm_repo, field_repo, crop_repo = FarmRepository(session), FieldRepository(session), CropRepository(session)
            fields = FieldService(farm_repo, field_repo)
            crops = CropService(field_repo, crop_repo)
            field_ids = [f.id for farm in farm_repo.list() for f in fields.list_for_farm(farm.id)]
            if not field_ids:
                print("No fields to process.")
                return
            batch_id = submit(RecommendationService(fields, crops), field_ids)
            print(f"submitted batch {batch_id} with {len(field_ids)} fields. Run 'collect' later.")
        finally:
            session.close()
    else:
        summary = collect()
        print(f"batch {summary['batch_id']}: {summary['status']}, saved {summary['saved']}, errors {len(summary['errors'])}")
        for error in summary["errors"]:
            print("  -", error)


if __name__ == "__main__":
    main()
