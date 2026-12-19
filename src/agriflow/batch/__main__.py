"""Run the nightly batch: python -m agriflow.batch submit | collect"""

import argparse

from agriflow.batch.recommendations import collect, submit
from agriflow.db.session import get_session_factory
from agriflow.repositories.batch_answer_repository import BatchAnswerRepository
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.batch_answer_service import BatchAnswerService
from agriflow.services.crop_service import CropService
from agriflow.services.field_service import FieldService
from agriflow.services.recommendation_service import RecommendationService


def main() -> None:
    parser = argparse.ArgumentParser(description="Nightly field recommendations as a Message Batch.")
    parser.add_argument("step", choices=["submit", "collect"])
    args = parser.parse_args()

    session = get_session_factory()()
    try:
        farm_repo, field_repo, crop_repo = FarmRepository(session), FieldRepository(session), CropRepository(session)
        fields = FieldService(farm_repo, field_repo)
        crops = CropService(field_repo, crop_repo)
        recommendations = RecommendationService(fields, crops)
        answers = BatchAnswerService(BatchAnswerRepository(session), recommendations)

        if args.step == "submit":
            field_ids = [f.id for farm in farm_repo.list() for f in fields.list_for_farm(farm.id)]
            if not field_ids:
                print("No fields to process.")
                return
            batch_id = submit(recommendations, answers, field_ids)
            print(f"submitted batch {batch_id} with {len(field_ids)} fields. Run 'collect' later.")
        else:
            summary = collect(answers)
            print(f"batch {summary['batch_id']}: {summary['status']}, saved {summary['saved']}, errors {len(summary['errors'])}")
            if summary.get("message"):
                print(" ", summary["message"])
            for error in summary["errors"]:
                print("  -", error)
    finally:
        session.close()


if __name__ == "__main__":
    main()
