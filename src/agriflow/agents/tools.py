"""Tools Claude may call. All are read-only in Phase 6.

CCA topics: tool design (clear names and descriptions), strict schemas, and never trusting
model-supplied input: every call is validated with Pydantic before it runs, and failures
are returned to Claude as an error result instead of crashing the loop.
"""

import json
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, ValidationError

from agriflow.services.crop_service import CropService
from agriflow.services.errors import BusinessRuleError, NotFoundError
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService

MAX_ITEMS_PER_CALL = 20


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
]


class _FarmId(BaseModel):
    model_config = ConfigDict(extra="forbid")
    farm_id: UUID


class _FieldId(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field_id: UUID


class _NoInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolExecutor:
    def __init__(self, farms: FarmService, fields: FieldService, crops: CropService) -> None:
        self._farms = farms
        self._fields = fields
        self._crops = crops
        self._handlers = {
            "list_farms": (_NoInput, self._list_farms),
            "get_farm": (_FarmId, self._get_farm),
            "list_fields": (_FarmId, self._list_fields),
            "list_crops": (_FieldId, self._list_crops),
        }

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
