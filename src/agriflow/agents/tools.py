"""Tools Claude may call. All are read-only.

CCA topics: tool design (clear names and descriptions), strict schemas, and never trusting
model-supplied input: every call is validated with Pydantic before it runs, and failures
are returned to Claude as an error result instead of crashing the loop.

Phase 8 added search_knowledge, which lets the assistant look up passages from the
knowledge base and cite the document and page.
"""

import json
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agriflow.services.crop_service import CropService
from agriflow.services.errors import BusinessRuleError, NotFoundError
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService
from agriflow.services.knowledge_service import KnowledgeService
from agriflow.services.reading_service import MAX_DAYS, MAX_FORECAST_HOURS, ReadingService

MAX_ITEMS_PER_CALL = 20
MAX_PASSAGE_CHARS = 600


def _strict_object(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "list_farms",
        "description": "List all farms the user manages, with their ids, names and regions.",
        "strict": True,
        "input_schema": _strict_object({}),
    },
    {
        "name": "get_farm",
        "description": "Get one farm by its id.",
        "strict": True,
        "input_schema": _strict_object(
            {"farm_id": {"type": "string", "description": "The farm's UUID."}}
        ),
    },
    {
        "name": "list_fields",
        "description": "List the fields on a farm, with area in hectares and soil type.",
        "strict": True,
        "input_schema": _strict_object(
            {"farm_id": {"type": "string", "description": "The farm's UUID."}}
        ),
    },
    {
        "name": "list_crops",
        "description": "List the crops planted in a field, with sowing and harvest dates.",
        "strict": True,
        "input_schema": _strict_object(
            {"field_id": {"type": "string", "description": "The field's UUID."}}
        ),
    },
    {
        "name": "get_soil_moisture",
        "description": (
            "Get soil moisture readings for a field over the last few days: the latest reading, "
            "the minimum, maximum and mean, and the daily means. Each result says its source. "
            "A source of 'simulated' means the reading is generated for testing, not measured in the field, "
            "and the answer must say so. Returns no readings when none are stored for the period."
        ),
        "strict": True,
        "input_schema": _strict_object(
            {
                "field_id": {"type": "string", "description": "The field's UUID."},
                "days": {
                    "type": "integer",
                    "description": f"How many days back to look, from 1 to {MAX_DAYS}.",
                },
            }
        ),
    },
    {
        "name": "get_soil_temperature",
        "description": (
            "Get soil temperature in degrees Celsius for a field over the last few days, at 30 cm: "
            "the latest reading, the minimum, maximum and mean, and the daily means. Each result says its "
            "source; 'simulated' means generated test data, not measured in the field, and the answer must say so. "
            "Use this for soil temperature, not for air temperature (use get_weather for that)."
        ),
        "strict": True,
        "input_schema": _strict_object(
            {
                "field_id": {"type": "string", "description": "The field's UUID."},
                "days": {
                    "type": "integer",
                    "description": f"How many days back to look, from 1 to {MAX_DAYS}.",
                },
            }
        ),
    },
    {
        "name": "get_irrigation",
        "description": (
            "Get irrigation for a field over the last few days: how many times it was watered, the total "
            "water applied in mm, and the latest events. Each result says its source; 'simulated' means "
            "generated test data, and the answer must say so. Returns no events when none are stored."
        ),
        "strict": True,
        "input_schema": _strict_object(
            {
                "field_id": {"type": "string", "description": "The field's UUID."},
                "days": {
                    "type": "integer",
                    "description": f"How many days back to look, from 1 to {MAX_DAYS}.",
                },
            }
        ),
    },
    {
        "name": "get_weather",
        "description": (
            "Get weather for a farm over the last few days: total rain, the temperature range, the mean "
            "humidity and the daily rain. Each result says its source; a source of 'simulated' means generated "
            "test data, and the answer must say so. Returns no readings when none are stored for the period."
        ),
        "strict": True,
        "input_schema": _strict_object(
            {
                "farm_id": {"type": "string", "description": "The farm's UUID."},
                "days": {
                    "type": "integer",
                    "description": f"How many days back to look, from 1 to {MAX_DAYS}.",
                },
            }
        ),
    },
    {
        "name": "get_soil_moisture_forecast",
        "description": (
            "Forecast soil moisture for a field for the next hours, from the stored readings. "
            "The result includes a reliability check: the error of the forecast and of a naive "
            "'same as now' forecast over the last 7 days. Explain the forecast as an estimate, "
            "say how reliable it was, and say when it is simulated (see each result's sources). "
            "Use get_soil_moisture for what has already been measured."
        ),
        "strict": True,
        "input_schema": _strict_object(
            {
                "field_id": {"type": "string", "description": "The field's UUID."},
                "hours": {
                    "type": "integer",
                    "description": f"How many hours ahead to forecast, from 1 to {MAX_FORECAST_HOURS}.",
                },
            }
        ),
    },
    {
        "name": "search_knowledge",
        "description": (
            "Search the agronomy knowledge base of uploaded documents for passages that answer a "
            "question. Returns passages with their document title and page number. Use it for "
            "general farming guidance (such as lime, fertiliser or pH advice), and cite the "
            "document and page when you use it. Returns nothing when no passage is relevant."
        ),
        "strict": True,
        "input_schema": _strict_object(
            {
                "question": {
                    "type": "string",
                    "description": "The question to search for, in plain words.",
                }
            }
        ),
    },
]


# Anthropic's code execution server tool. Claude runs short Python in Anthropic's sandbox, so it
# can compute statistics on readings (means, trends, correlations) instead of estimating them.
# It is not a client tool: no handler here. The result arrives as server_tool_use and
# bash_code_execution_tool_result blocks in the same response. No beta header is needed.
CODE_EXECUTION_TOOL: dict[str, Any] = {"type": "code_execution_20260521", "name": "code_execution"}


class _FarmId(BaseModel):
    model_config = ConfigDict(extra="forbid")
    farm_id: UUID


class _FieldId(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field_id: UUID


class _NoInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _FieldDays(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field_id: UUID
    days: int = Field(default=7, ge=1, le=MAX_DAYS)


class _FieldHours(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field_id: UUID
    hours: int = Field(default=24, ge=1, le=MAX_FORECAST_HOURS)


class _FarmDays(BaseModel):
    model_config = ConfigDict(extra="forbid")
    farm_id: UUID
    days: int = Field(default=7, ge=1, le=MAX_DAYS)


class _Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=1000)


class ToolExecutor:
    def __init__(
        self,
        farms: FarmService,
        fields: FieldService,
        crops: CropService,
        knowledge: KnowledgeService | None = None,
        readings: ReadingService | None = None,
    ) -> None:
        self._farms = farms
        self._fields = fields
        self._crops = crops
        self._knowledge = knowledge
        self._readings = readings
        self._handlers = {
            "list_farms": (_NoInput, self._list_farms),
            "get_farm": (_FarmId, self._get_farm),
            "list_fields": (_FarmId, self._list_fields),
            "list_crops": (_FieldId, self._list_crops),
            "search_knowledge": (_Question, self._search_knowledge),
            "get_soil_moisture": (_FieldDays, self._get_soil_moisture),
            "get_weather": (_FarmDays, self._get_weather),
            "get_soil_moisture_forecast": (_FieldHours, self._get_soil_moisture_forecast),
            "get_soil_temperature": (_FieldDays, self._get_soil_temperature),
            "get_irrigation": (_FieldDays, self._get_irrigation),
        }

    def definitions(self) -> list[dict[str, Any]]:
        """The tools to offer Claude for this question.

        When the knowledge base is empty, search_knowledge is left out, so a question
        takes one round instead of two. The search would only return nothing.
        """
        unavailable = set()
        if self._knowledge is None or not self._knowledge.has_documents():
            unavailable.add("search_knowledge")
        if self._readings is None:
            unavailable |= {
                "get_soil_moisture",
                "get_soil_temperature",
                "get_weather",
                "get_soil_moisture_forecast",
                "get_irrigation",
            }
        return [d for d in TOOL_DEFINITIONS if d["name"] not in unavailable]

    def run(self, name: str, raw_input: dict[str, Any]) -> tuple[str, bool]:
        """Return (JSON text for Claude, is_error)."""
        if name not in self._handlers:
            return f"Unknown tool '{name}'.", True
        model, handler = self._handlers[name]
        try:
            args = model.model_validate(raw_input)
            result = handler(args)
        except ValidationError:
            return "The tool input was not valid for this tool.", True
        except NotFoundError as exc:
            return str(exc), True
        except BusinessRuleError as exc:
            return str(exc), True
        return json.dumps(result, default=str), False

    def _list_farms(self, _: _NoInput) -> list[dict]:
        return [f.model_dump(mode="json") for f in self._farms.list()][:MAX_ITEMS_PER_CALL]

    def _get_farm(self, args: _FarmId) -> dict:
        return self._farms.get(args.farm_id).model_dump(mode="json")

    def _list_fields(self, args: _FarmId) -> list[dict]:
        fields = self._fields.list_for_farm(args.farm_id)[:MAX_ITEMS_PER_CALL]
        return [f.model_dump(mode="json") for f in fields]

    def _list_crops(self, args: _FieldId) -> list[dict]:
        crops = self._crops.list_for_field(args.field_id)[:MAX_ITEMS_PER_CALL]
        return [c.model_dump(mode="json") for c in crops]

    def _get_soil_moisture(self, args: _FieldDays) -> dict:
        if self._readings is None:
            raise BusinessRuleError("Soil moisture readings are not available right now.")
        return self._readings.soil_moisture_summary(args.field_id, args.days)

    def _get_soil_moisture_forecast(self, args: _FieldHours) -> dict:
        if self._readings is None:
            raise BusinessRuleError("Soil moisture forecasts are not available right now.")
        return self._readings.soil_moisture_forecast(args.field_id, args.hours)

    def _get_soil_temperature(self, args: _FieldDays) -> dict:
        if self._readings is None:
            raise BusinessRuleError("Soil temperature readings are not available right now.")
        return self._readings.soil_temperature_summary(args.field_id, args.days)

    def _get_irrigation(self, args: _FieldDays) -> dict:
        if self._readings is None:
            raise BusinessRuleError("Irrigation records are not available right now.")
        return self._readings.irrigation_summary(args.field_id, args.days)

    def _get_weather(self, args: _FarmDays) -> dict:
        if self._readings is None:
            raise BusinessRuleError("Weather readings are not available right now.")
        return self._readings.weather_summary(args.farm_id, args.days)

    def _search_knowledge(self, args: _Question) -> dict:
        if self._knowledge is None:
            raise BusinessRuleError("The knowledge base is not available right now.")
        hits = self._knowledge.search(args.question)
        if not hits:
            # An empty result is not an error: Claude should say the documents do not cover it.
            return {"passages": [], "note": "No relevant passage was found in the knowledge base."}
        return {
            "passages": [
                {
                    "document": h.document_title,
                    "page": h.page,
                    "text": h.text[:MAX_PASSAGE_CHARS],
                    "similarity": round(h.similarity, 3),
                }
                for h in hits
            ]
        }
