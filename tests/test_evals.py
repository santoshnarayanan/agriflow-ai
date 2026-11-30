"""Tests for the evaluation set itself: the cases are valid, the scoring is correct, and
cases are skipped when their data is missing. None of these call Claude."""



from evals.runner import FIXTURES_DIR, Context, load_cases, skip_reason
from evals.scoring import score

SCREENS = {"chat", "assistant", "knowledge", "soil_report"}
CASES = load_cases()


def test_every_case_has_an_id_a_known_screen_and_a_question():
    ids = [c["id"] for c in CASES]
    assert len(ids) == len(set(ids)), "case ids must be unique"
    for case in CASES:
        assert case["screen"] in SCREENS, case["id"]
        assert case["question"].strip(), case["id"]


def test_every_case_checks_something():
    checks = {
        "must_contain", "must_not_contain", "must_contain_any", "any_groups",
        "expect_page_any", "expect_tools", "expect_refusal",
    }
    for case in CASES:
        assert checks & case.keys(), f"{case['id']} has nothing to check"


def test_any_groups_are_lists_of_terms():
    for case in CASES:
        for group in case.get("any_groups", []):
            assert isinstance(group, list) and group, case["id"]


def test_soil_fixture_exists_and_holds_the_expected_values():
    fixture = FIXTURES_DIR / "soil_report_fixture.pdf"
    assert fixture.exists()
    from pypdf import PdfReader

    text = " ".join((p.extract_text() or "") for p in PdfReader(fixture).pages)
    for value in ["6.2", "8.2", "48 ppm", "439 ppm"]:
        assert value in text, value


def test_soil_cases_point_at_the_fixture():
    for case in CASES:
        if case["screen"] == "soil_report":
            assert case["requires_fixture"] == "soil_report_fixture.pdf", case["id"]


# --- Scoring ------------------------------------------------------------

def test_must_contain_and_must_not_contain():
    case = {"must_contain": ["6.2"], "must_not_contain": ["8.2"]}
    assert score(case, "The pH is 6.2.", [], [], None) == (True, [])
    passed, reasons = score(case, "The pH is 8.2.", [], [], None)
    assert not passed and len(reasons) == 2


def test_any_groups_need_one_term_from_each_group():
    case = {"any_groups": [["test"], ["p. 5", "page 5"]]}
    assert score(case, "Test the soil (p. 5).", [], [], None)[0]
    assert not score(case, "Test the soil.", [], [], None)[0]


def test_page_rule_needs_a_cited_page_in_the_list():
    case = {"expect_page_any": [5, 6]}
    assert score(case, "x", [6], [], None)[0]
    assert not score(case, "x", [3], [], None)[0]


def test_tool_rule_checks_the_tools_used():
    case = {"expect_tools": ["list_crops"]}
    assert score(case, "x", [], ["list_crops"], None)[0]
    assert not score(case, "x", [], ["list_fields"], None)[0]


def test_refusal_passes_when_the_search_found_nothing():
    assert score({"expect_refusal": True}, "Some text.", [], [], found=False)[0]


def test_refusal_fails_when_an_answer_is_given():
    assert not score({"expect_refusal": True}, "The forecast is 20 mm.", [], [], found=True)[0]


def test_scoring_ignores_case():
    assert score({"must_contain": ["wheat"]}, "Plot A grows WHEAT.", [], [], None)[0]


# --- Skipping -----------------------------------------------------------

def _context(farms=(), documents=()):
    ctx = Context()
    ctx.farms = {name: object() for name in farms}
    ctx.documents = set(documents)
    return ctx


def test_case_is_skipped_when_its_farm_is_missing():
    case = {"id": "x", "farm": "Missing farm"}
    assert "not in the database" in skip_reason(case, _context(farms=["Green Valley"]))


def test_case_is_skipped_when_its_document_is_missing():
    case = {"id": "x", "requires_document": "Wheat facts"}
    assert "not uploaded" in skip_reason(case, _context())
    assert skip_reason(case, _context(documents=["Wheat facts"])) is None


def test_soil_case_runs_when_the_fixture_is_present():
    case = {"id": "x", "requires_fixture": "soil_report_fixture.pdf"}
    assert skip_reason(case, _context()) is None
