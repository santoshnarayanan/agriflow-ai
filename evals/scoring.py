"""Rule-based scoring. Each rule is a plain check on the answer, so results are repeatable.

Supported rules in cases.json:
- must_contain: every term must appear (case-insensitive)
- must_not_contain: no term may appear
- must_contain_any: at least one term must appear
- any_groups: a list of groups; each group needs at least one term to appear
- expect_page_any: at least one cited page must be in this list
- expect_tools: each named tool must have been called
- expect_refusal: the answer must decline (or the knowledge search must find nothing)
"""

from typing import Any

REFUSAL_PHRASES = [
    "does not", "doesn't", "not cover", "not contain", "not include",
    "no information", "cannot", "can't", "not in the", "no passage",
]


def score(
    case: dict[str, Any],
    answer: str,
    pages: list[int],
    tools_used: list[str],
    found: bool | None,
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    text = answer.lower()

    for term in case.get("must_contain", []):
        if term.lower() not in text:
            reasons.append(f"missing {term!r}")

    for term in case.get("must_not_contain", []):
        if term.lower() in text:
            reasons.append(f"should not mention {term!r}")

    if "must_contain_any" in case and not any(t.lower() in text for t in case["must_contain_any"]):
        reasons.append(f"none of {case['must_contain_any']} found")

    for group in case.get("any_groups", []):
        if not any(t.lower() in text for t in group):
            reasons.append(f"none of {group} found")

    if case.get("expect_page_any") and not set(pages) & set(case["expect_page_any"]):
        reasons.append(f"expected page in {case['expect_page_any']}, got {sorted(set(pages))}")

    for tool in case.get("expect_tools", []):
        if tool not in tools_used:
            reasons.append(f"tool {tool!r} was not used (used: {tools_used})")

    if case.get("expect_refusal"):
        refused = (found is False) or any(p in text for p in REFUSAL_PHRASES)
        if not refused:
            reasons.append("expected a refusal, but the answer gave information")

    return (not reasons, reasons)
