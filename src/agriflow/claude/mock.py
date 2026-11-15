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


_MOCK_VALUES = {
    "FieldRecommendation": {
        "summary": "Mock recommendation: check soil moisture before the next irrigation.",
        "urgency": "low",
        "actions": ["Check soil moisture at 15 cm depth.", "Irrigate only if moisture is below the crop's target."],
        "confidence": "low",
        "data_gaps": ["No soil moisture readings are recorded yet."],
    },
}
