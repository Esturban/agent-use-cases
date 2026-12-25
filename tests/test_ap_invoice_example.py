"""Example 45: scenario labels match the mock records, and every clean invoice has a tier."""
import re
import sys
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "45-ap-invoice-processor"


@pytest.fixture
def example(monkeypatch):
    monkeypatch.syspath_prepend(str(EXAMPLE))
    import main
    from src import prompts, schema, tools

    yield main, prompts, schema, tools
    for name in [m for m in sys.modules if m == "main" or m.split(".")[0] == "src"]:
        del sys.modules[name]


def test_only_the_invoice_without_a_receipt_is_labelled_missing_gr(example):
    main, _, _, tools = example
    for label, text in main.SCENARIOS:
        po = re.search(r"PO-\d{4}-\d{3}", text).group()
        assert ("missing GR" in label) == (tools.lookup_gr(po) is None), label


def test_clean_invoices_of_10000_or_more_have_an_approval_rule(example):
    _, prompts, schema, _ = example
    tier = schema.MatchResult.model_fields["approval_tier"].description
    for text in (prompts.MATCHER_PROMPT.content, tier):
        assert re.search(r"line_manager.*clean", text), text
        assert re.search(r"finance_controller.*clean", text), text
