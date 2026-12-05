---
name: agronomy-domain
description: Use when working on farm, field, crop, soil, weather, irrigation, yield, disease, or recommendation logic in AGRIFLOW-AI. Gives the domain hierarchy and units to keep consistent.
---

# Agronomy domain reference

Hierarchy (from `project-knowledge/Project Envison.txt`):
Farm -> Field -> Crop -> (YieldRecord, DiseaseObservation); Field -> (SoilProfile, WeatherRecord, SensorReading, IrrigationEvent, SatelliteObservation, Recommendation, Alert)

Phase 2 owns Farm, Field, Crop. Phase 10 (TimescaleDB) stores soil moisture, soil temperature, weather and irrigation events. Sensor, yield, disease and satellite tables come later.

Units to use consistently:
- Area: hectares (ha). Store as numeric; convert acres at the input boundary only.
- Soil moisture: volumetric percent (%). Soil temperature: degrees Celsius.
- Water: millimetres (mm) for irrigation depth, litres for volume.
- Yield: kilograms per hectare (kg/ha).
- Timestamps: UTC, timezone-aware.

Keep the Claude prompts in plain agronomic language. Recommendations must state their inputs and confidence so farmers can check them.
