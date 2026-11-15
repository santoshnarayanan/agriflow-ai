"""Mock responses for tests and offline work. Spends no credits."""

from dataclasses import dataclass

MOCK_REPLY = "This is a mock agronomist reply. Real answers come from Claude when mock mode is off."


@dataclass
class MockUsage:
    input_tokens: int = 10
    output_tokens: int = 5


@dataclass
class MockTextBlock:
    text: str
    type: str = "text"


@dataclass
class MockMessage:
    content: list
    usage: MockUsage
    stop_reason: str = "end_turn"


def mock_message(text: str = "mock reply") -> MockMessage:
    return MockMessage(content=[MockTextBlock(text=text)], usage=MockUsage())


def mock_structured(output_format):
    """Return a valid example of the requested Pydantic model, with no API call."""
    from pydantic import BaseModel

    if not issubclass(output_format, BaseModel):
        raise TypeError("mock_structured only supports Pydantic models")
    return output_format.model_validate(_MOCK_VALUES.get(output_format.__name__, {}))


MOCK_DOCUMENT_ANSWER = "Mock answer: the report recommends checking soil pH before the next sowing."
MOCK_DOCUMENT_CITATIONS = [
    {"quote": "Soil pH should be checked before sowing.", "document": "mock-report.pdf", "page": 1}
]

_MOCK_VALUES = {
    "DiagnosisAssessment": {
        "summary": "Mock assessment: the photo shows leaf discolouration.",
        "likely_issues": ["Nutrient deficiency", "Early fungal infection"],
        "confidence": "low",
        "recommended_steps": [
            "Photograph the underside of the leaves in daylight.",
            "Ask a local agronomist to inspect the field.",
        ],
        "photo_limitations": ["Roots and soil are not visible."],
        "seek_expert": True,
    },
    "FieldRecommendation": {
        "summary": "Mock recommendation: check soil moisture before the next irrigation.",
        "urgency": "low",
        "actions": ["Check soil moisture at 15 cm depth.", "Irrigate only if moisture is below the crop's target."],
        "confidence": "low",
        "data_gaps": ["No soil moisture readings are recorded yet."],
    },
}
