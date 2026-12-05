"""Read real sensor readings from a CSV file, checking every row before anything is stored.

The file is all-or-nothing: if any row is invalid, nothing is imported and the error list names
each bad line. Rows labelled 'simulated' are refused, so test data never enters the real tables.

Each kind has its own columns:
  soil_moisture:    field_id, observed_at, depth_cm, moisture_pct, source
  soil_temperature: field_id, observed_at, depth_cm, temperature_c, source
  weather:          farm_id, observed_at, temp_c, rain_mm, humidity_pct, source
  irrigation:       field_id, observed_at, applied_mm, source
"""

import csv
from dataclasses import dataclass, field
from io import StringIO
from typing import Any

from pydantic import BaseModel, ValidationError

from agriflow.domain.timeseries import (
    IrrigationEvent,
    SoilMoistureReading,
    SoilTemperatureReading,
    WeatherReading,
)
from agriflow.forecasting.simulate import SIMULATED

KINDS: dict[str, tuple[type[BaseModel], list[str]]] = {
    "soil_moisture": (
        SoilMoistureReading,
        ["field_id", "observed_at", "depth_cm", "moisture_pct", "source"],
    ),
    "soil_temperature": (
        SoilTemperatureReading,
        ["field_id", "observed_at", "depth_cm", "temperature_c", "source"],
    ),
    "weather": (
        WeatherReading,
        ["farm_id", "observed_at", "temp_c", "rain_mm", "humidity_pct", "source"],
    ),
    "irrigation": (IrrigationEvent, ["field_id", "observed_at", "applied_mm", "source"]),
}


@dataclass
class ImportResult:
    rows: list[BaseModel] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def parse_csv(kind: str, text: str) -> ImportResult:
    """Parse and validate every row. Returns the valid rows only if there are no errors."""
    if kind not in KINDS:
        raise ValueError(f"Unknown kind '{kind}'. Use one of: {', '.join(KINDS)}")
    model, columns = KINDS[kind]
    reader = csv.DictReader(StringIO(text))
    if reader.fieldnames is None or [c.strip() for c in reader.fieldnames] != columns:
        raise ValueError(f"The header must be exactly: {','.join(columns)}")

    result = ImportResult()
    for line_no, raw in enumerate(reader, start=2):  # line 1 is the header
        row: dict[str, Any] = {k.strip(): (v or "").strip() for k, v in raw.items() if k}
        if row.get("source") == SIMULATED:
            result.errors.append(f"line {line_no}: source 'simulated' is not allowed in an import")
            continue
        try:
            result.rows.append(model.model_validate(row))
        except ValidationError as exc:
            first = exc.errors()[0]
            loc = ".".join(str(p) for p in first["loc"]) or "row"
            result.errors.append(f"line {line_no}: {loc}: {first['msg']}")
    if not result.rows and not result.errors:
        result.errors.append("The file has no data rows.")
    return result
