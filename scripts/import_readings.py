"""Import real sensor or weather readings from a CSV file (Phase 10).

Example: python scripts/import_readings.py --kind soil_moisture --file readings.csv
The whole file is checked first. If any row is wrong, nothing is stored and each bad line is printed.
"""

import argparse
import sys
from pathlib import Path

from sqlalchemy import select

from agriflow.db.models import FarmRow, FieldRow
from agriflow.db.session import get_session_factory
from agriflow.domain.timeseries import IrrigationEvent, SoilMoistureReading, SoilTemperatureReading
from agriflow.imports.readings_csv import KINDS, parse_csv
from agriflow.repositories.reading_repository import ReadingRepository


def main() -> int:
    parser = argparse.ArgumentParser(description="Import real readings from a CSV file.")
    parser.add_argument("--kind", required=True, choices=sorted(KINDS))
    parser.add_argument("--file", required=True, type=Path)
    args = parser.parse_args()

    result = parse_csv(args.kind, args.file.read_text(encoding="utf-8"))
    if result.errors:
        print(f"Nothing imported. {len(result.errors)} problem(s):")
        for error in result.errors[:50]:
            print(f"  {error}")
        return 1

    with get_session_factory()() as session:
        repo = ReadingRepository(session)
        if args.kind == "weather":
            known = {f.id for f in session.scalars(select(FarmRow)).all()}
            ids = {r.farm_id for r in result.rows}
        else:
            known = {f.id for f in session.scalars(select(FieldRow)).all()}
            ids = {r.field_id for r in result.rows}
        unknown = ids - known
        if unknown:
            print(f"Nothing imported. Unknown ids: {', '.join(sorted(str(i) for i in unknown))}")
            return 1

        if args.kind == "soil_moisture":
            stored = repo.add_soil([r for r in result.rows if isinstance(r, SoilMoistureReading)])
        elif args.kind == "soil_temperature":
            stored = repo.add_soil_temperature(
                [r for r in result.rows if isinstance(r, SoilTemperatureReading)]
            )
        elif args.kind == "weather":
            stored = repo.add_weather(result.rows)
        else:
            stored = repo.add_irrigation([r for r in result.rows if isinstance(r, IrrigationEvent)])

    skipped = len(result.rows) - stored
    print(f"Imported {stored} {args.kind} row(s); {skipped} already stored were skipped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
