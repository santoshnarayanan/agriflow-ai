"""CSV import of real readings: validation only, no database needed."""

import pytest

from agriflow.imports.readings_csv import parse_csv

FIELD = "6f0e5d9e-3c1a-4b8e-9a4e-2f1d7c9b8a10"
SOIL_HEADER = "field_id,observed_at,depth_cm,moisture_pct,source"


def test_valid_soil_file_is_parsed_into_readings():
    text = f"{SOIL_HEADER}\n{FIELD},2026-12-01T06:00:00+00:00,30,24.5,sensor-7\n"
    result = parse_csv("soil_moisture", text)
    assert result.errors == []
    assert len(result.rows) == 1
    assert result.rows[0].moisture_pct == 24.5
    assert result.rows[0].source == "sensor-7"


def test_one_bad_row_rejects_the_whole_file_and_names_the_line():
    text = (
        f"{SOIL_HEADER}\n"
        f"{FIELD},2026-12-01T06:00:00+00:00,30,24.5,sensor-7\n"
        f"{FIELD},2026-12-01T07:00:00+00:00,30,140,sensor-7\n"  # moisture above 100
    )
    result = parse_csv("soil_moisture", text)
    assert result.errors and result.errors[0].startswith("line 3:")
    assert "moisture_pct" in result.errors[0]


def test_timestamp_without_timezone_is_refused():
    text = f"{SOIL_HEADER}\n{FIELD},2026-12-01T06:00:00,30,24.5,sensor-7\n"
    result = parse_csv("soil_moisture", text)
    assert any("timezone" in e for e in result.errors)


def test_simulated_source_is_refused_in_an_import():
    text = f"{SOIL_HEADER}\n{FIELD},2026-12-01T06:00:00+00:00,30,24.5,simulated\n"
    result = parse_csv("soil_moisture", text)
    assert result.rows == []
    assert "not allowed" in result.errors[0]


def test_wrong_header_is_an_error_before_any_row_is_read():
    with pytest.raises(ValueError, match="header must be exactly"):
        parse_csv("soil_moisture", "field,time,depth,moisture\n")


def test_unknown_kind_is_an_error():
    with pytest.raises(ValueError, match="Unknown kind"):
        parse_csv("rainbow", "")


def test_empty_file_says_so():
    result = parse_csv("irrigation", "field_id,observed_at,applied_mm,source\n")
    assert result.errors == ["The file has no data rows."]
