"""Step 1: one cheap call to confirm key, billing and model work.

Run from the project root:
    python scripts/hello_claude.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agriflow.claude.client import estimate_cost_usd, get_client, log_usage
from agriflow.config import settings


def main() -> None:
    if settings.mock_claude:
        print("AGRIFLOW_MOCK_CLAUDE=true, so no real call is made.")
        return
    if not settings.anthropic_api_key:
        print("ANTHROPIC_API_KEY is empty. Fill in .env and run again.")
        return

    client = get_client()
    response = client.messages.create(
        model=settings.model,
        max_tokens=settings.max_output_tokens,
        messages=[
            {
                "role": "user",
                "content": "In one sentence, why does soil moisture matter for irrigation?",
            }
        ],
    )

    text = "".join(block.text for block in response.content if block.type == "text")
    print(text)
    print("---")
    print(f"stop_reason: {response.stop_reason}")
    log_usage(settings.model, response.usage.input_tokens, response.usage.output_tokens)
    cost = estimate_cost_usd(settings.model, response.usage.input_tokens, response.usage.output_tokens)
    print(f"estimated cost: ${cost:.6f}")


if __name__ == "__main__":
    main()
