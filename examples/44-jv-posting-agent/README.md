# 44 · JV Posting Agent

Converts business event descriptions into balanced, GL-coded double-entry journal entry payloads.

<picture>
  <source media="(max-width: 767px)" srcset="workflow-phone.svg">
  <img alt="A model drafts the journal lines for a business event, code checks that debits equal credits, and the posting is approved or rejected." src="workflow.svg">
</picture>

Example [97 Ledger Integrity Supervisor](../97-ledger-integrity-supervisor) adapts this balance check.

**Business problem:** Finance teams construct journal entries manually from business events, introducing miscoding and imbalance errors across thousands of postings per period.

**Harness focus:** double-entry validation gate — the LLM assigns accounts from a chart of accounts; `calculator.py` enforces the balance constraint deterministically. LLM arithmetic is never trusted for financial correctness. Any imbalanced posting returns `posting_status=rejected`.

**How to run:**
```
cp .env.example .env  # add OPENAI_API_KEY
python examples/44-jv-posting-agent/main.py
```

**Colab workbook:** `jv_posting_workbook.ipynb`
**Gradio demo:** `python examples/44-jv-posting-agent/demo.py` (set `OPENAI_API_KEY` to an OpenRouter key)
