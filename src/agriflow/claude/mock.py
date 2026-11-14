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
