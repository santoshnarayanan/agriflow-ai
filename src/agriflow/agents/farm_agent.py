"""Farm assistant with tools: a bounded tool-use loop.

The loop is written by hand so each step is visible:
  ask Claude -> if it asks for tools, run them -> send results back -> repeat,
  stopping when Claude answers, when a safety stop occurs, or after MAX_TOOL_ROUNDS.

CCA topics: the agentic loop, stop_reason handling, tool results with is_error,
bounded iterations, and cost control.
"""

from uuid import UUID

from agriflow.agents.schemas import AgentAnswer
from agriflow.agents.tools import CODE_EXECUTION_TOOL, ToolExecutor
from agriflow.claude.client import create_message, text_of
from agriflow.config import settings
from agriflow.services.chat_service import AGRONOMIST_RULES


class FarmAgent:
    def __init__(self, executor: ToolExecutor) -> None:
        self._executor = executor

    def answer(self, question: str, farm_id: UUID | None = None) -> AgentAnswer:
        system = AGRONOMIST_RULES + (
            "\n\nYou can look up the user's data with the tools. "
            "Call a tool whenever you need a fact, rather than guessing. "
            "Before saying what is or is not planted on a field, call list_crops for that field. "
            "Never say you did not check when a tool could have answered. "
            "For soil moisture, call get_soil_moisture; for soil temperature, call get_soil_temperature; for a forecast, call get_soil_moisture_forecast and "
            "explain it as an estimate with its reliability check; for rain and temperature, call get_weather; for watering, call get_irrigation. "
            "If a result's source is 'simulated', say the figures are simulated test data, not field measurements. "
            "For general farming guidance, use search_knowledge, and cite the document and page "
            "of any passage you rely on. If it finds nothing, say that your documents do not cover "
            "the question, then give general guidance and label it clearly as general knowledge, "
            "not from a document the user uploaded."
        )
        if settings.code_execution_enabled:
            system += (
                "\nYou can run Python with the code_execution tool. For any calculation over the "
                "readings (averages, totals, counts, comparisons between days or groups), run the "
                "code instead of working the numbers out in your head, and give the computed figure. "
                "Use the daily figures from the tools as the input."
            )
        if farm_id is not None:
            system += f"\nThe user is asking about the farm with id {farm_id}."

        messages: list[dict] = [{"role": "user", "content": question}]
        tools_used: list[str] = []

        for _ in range(settings.max_tool_rounds + 1):
            tools = self._executor.definitions()
            if settings.code_execution_enabled:
                tools = [*tools, CODE_EXECUTION_TOOL]
            response = create_message(system, messages, tools=tools)
            # Server tools (code execution) run inside the response, so record them here, whatever the stop reason.
            tools_used.extend(b.name for b in response.content if b.type == "server_tool_use")

            if response.stop_reason == "refusal":
                return AgentAnswer(
                    text="I can't help with that request.",
                    tools_used=tools_used,
                    stop_reason="refusal",
                )
            if response.stop_reason == "max_tokens":
                return AgentAnswer(
                    text=text_of(response.content)
                    + "\n\n[The answer was cut short. Ask a narrower question.]",
                    tools_used=tools_used,
                    stop_reason="max_tokens",
                )
            if response.stop_reason == "pause_turn":
                # A server-side tool (code execution) is still running. Send the turn back
                # unchanged so Claude can continue. The round limit still applies.
                messages.append({"role": "assistant", "content": response.content})
                continue
            if response.stop_reason != "tool_use":
                return AgentAnswer(
                    text=text_of(response.content),
                    tools_used=tools_used,
                    stop_reason=response.stop_reason or "end_turn",
                )

            # Keep Claude's whole turn (including tool_use blocks), then answer each tool call.
            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                output, is_error = self._executor.run(block.name, dict(block.input))
                tools_used.append(block.name)
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": output,
                        "is_error": is_error,
                    }
                )
            messages.append({"role": "user", "content": results})

        return AgentAnswer(
            text="I could not finish looking that up within the tool limit. Try a narrower question.",
            tools_used=tools_used,
            stop_reason="tool_limit",
        )
