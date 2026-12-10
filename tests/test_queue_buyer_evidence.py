"""Guards for queue ids 103-112: shape, evidence sources, scores, and no client leakage."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "examples" / "_queue" / "ideas.json"
EVIDENCE = ROOT / "examples" / "_queue" / "buyer_evidence.json"
NEW_IDS = list(range(103, 113))
REQUIRED = ["id", "slug", "status", "priority", "framework", "domain", "role",
            "harness_focus", "description", "synthetic_data", "free_api",
            "gradio_ready", "prerequisites", "buyer_evidence_ref", "buyer_score_total"]
SCORE_KEYS = {"buyer", "demand", "competition", "regional"}
# Generic leak shapes only; private names, if any, come from a git-ignored local file.
_PRIVATE = Path(__file__).with_name("private_terms.txt")
_EXTRA = [t.strip() for t in _PRIVATE.read_text().splitlines() if t.strip()] if _PRIVATE.exists() else []
LEAK = re.compile("|".join([r"cr[0-9a-z]{3}_", r"onmicrosoft", r"tenant[ _-]?id", r"(?-i:\b(?:DEV|TASK|OPS|CFO|CMO|CRO|CHRO|SALE|BSG)-\d+\b)",
                            r"sap\.[a-z]+\.[a-z]+", r"\.crm\d"] + [re.escape(t) for t in _EXTRA]), re.I)
PROSE_BAN = re.compile("—| -- ")


def load():
    return json.loads(QUEUE.read_text()), json.loads(EVIDENCE.read_text())


def new_entries():
    queue, _ = load()
    by_id = {e["id"]: e for e in queue["queue"]}
    return [by_id[i] for i in NEW_IDS if i in by_id]


def test_ten_new_entries_present_pending_and_unique():
    queue, _ = load()
    ids = [e["id"] for e in queue["queue"]]
    assert len(ids) == len(set(ids))
    assert [e["id"] for e in new_entries()] == NEW_IDS
    assert all(e["status"] == "pending" for e in new_entries())
    slugs = [e["slug"] for e in queue["queue"]]
    assert len(slugs) == len(set(slugs))


def test_required_fields_and_slug_matches_id():
    for e in new_entries():
        for k in REQUIRED:
            assert k in e, f"{e['id']} missing {k}"
        assert e["slug"].startswith(f"{e['id']}-")
        assert e["status"] == "pending"


def test_field_note_documents_new_fields():
    queue, _ = load()
    assert "buyer_evidence_ref" in queue["_field_notes"]
    assert "buyer_score_total" in queue["_field_notes"]


def test_evidence_scores_sum_and_range():
    _, ev = load()
    for e in new_entries():
        rec = ev["entries"][e["buyer_evidence_ref"]]
        assert set(rec["scores"]) == SCORE_KEYS
        assert all(isinstance(v, int) and 0 <= v <= 5 for v in rec["scores"].values())
        assert rec["total"] == sum(rec["scores"].values()) == e["buyer_score_total"]


def test_every_evidence_block_has_all_four_questions():
    _, ev = load()
    for e in new_entries():
        rec = ev["entries"][e["buyer_evidence_ref"]]
        assert rec["who_buys"]["summary"] and rec["who_buys"]["sources"]
        if rec["who_buys"]["sources"] == ["none-found"]:
            assert rec["scores"]["buyer"] <= 1, "no buyer source means buyer score at most 1"
        assert rec["search_demand"]["status"] in {"unverified", "proxy"}
        assert rec["competitors"], "need at least one competitor row"
        for c in rec["competitors"]:
            assert c["price_basis"] in {"official", "third-party", "quote-only", "unknown"}
            assert c["source"]
        assert rec["regional_pull"]["sources"]


def test_all_source_keys_resolve_to_https_urls_with_verification_flag():
    _, ev = load()
    srcs = ev["_sources"]
    for k, v in srcs.items():
        assert v["url"].startswith("https://")
        assert v["verified"] in {"fetched", "search-result-only"}
    used = set()
    for rec in ev["entries"].values():
        assert rec["who_buys"]["sources"] == ["none-found"] or "none-found" not in rec["who_buys"]["sources"]
        used.update(set(rec["who_buys"]["sources"]) - {"none-found"}, rec["regional_pull"]["sources"],
                    rec["search_demand"].get("proxy_sources", []))
        for c in rec["competitors"]:
            if c["source"] == "none-found":
                assert c["price_basis"] == "unknown"
            else:
                used.add(c["source"])
    assert used <= set(srcs), used - set(srcs)


def test_unverified_search_demand_is_never_scored_above_two():
    _, ev = load()
    for rec in ev["entries"].values():
        if rec["search_demand"]["status"] == "unverified":
            assert rec["scores"]["demand"] <= 2


def test_no_client_leakage_or_banned_separators_in_new_content():
    queue, ev = load()
    text = json.dumps(new_entries()) + json.dumps(ev)
    assert not LEAK.search(text), LEAK.search(text)
    assert not PROSE_BAN.search(text)


def test_files_under_400_lines():
    assert len(EVIDENCE.read_text().splitlines()) < 400
    assert len(Path(__file__).read_text().splitlines()) < 400
