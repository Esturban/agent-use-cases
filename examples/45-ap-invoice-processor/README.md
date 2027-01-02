# 45 · AP Invoice Processor

## Business Problem

Accounts-payable teams receive vendor invoices as unstructured documents and must
verify them against purchase orders and goods receipts before authorising payment.
Manual 3-way matching is slow, error-prone, and bottlenecks finance operations —
especially at month-end when invoice volumes spike.

<picture>
  <source media="(max-width: 767px)" srcset="workflow-phone.svg">
  <img alt="A model reads an invoice, code looks up the order and goods receipt, and the model compares them and picks who should approve it." src="workflow.svg">
</picture>

## How It Works

A 3-stage pipeline handles each invoice:

1. **LLM Extraction** (`gpt-4.1-nano`) — parses free-text invoice content into a
   structured `ExtractedInvoice` (vendor, invoice number, PO reference, line items,
   total amount).

2. **Deterministic Lookup** — `lookup_po()` and `lookup_gr()` retrieve the matching
   purchase order and goods receipt from mock data with no LLM involvement.

3. **LLM Match Classification** (`gpt-4.1-nano`) — compares invoice vs PO vs GR,
   classifies any discrepancies (`quantity_short`, `price_variance`, `gr_missing`,
   `po_not_found`, `duplicate`), assigns severity (`info`, `warn`, `block`), and
   picks the approval tier from the severity and total amount, following rules in its prompt.

Approval routing is chosen by the LLM, which is told these rules:

| Condition | Approval Tier |
|-----------|---------------|
| Clean + total < $10,000 | `auto_approve` |
| Clean or warn + total < $25,000 | `line_manager` |
| Clean or warn + total ≥ $25,000 | `finance_controller` |
| Block + total < $50,000 | `finance_controller` |
| Block + total ≥ $50,000 | `vp_finance` |

A clean invoice goes to the line manager from $10,000 and to the finance controller from $25,000.

## How to Run

```bash
# From the repo root
cp .env.example .env        # add your OPENAI_API_KEY (demo.py requires OPENROUTER_API_KEY)
pip install -r requirements.txt
python examples/45-ap-invoice-processor/main.py
```

The demo covers four scenarios:

1. **Clean match**: 4 cloud servers, $8,400, auto-approved
2. **Quantity short**: 100 chairs billed, only 85 received, line manager review
3. **Price variance and missing GR**: consulting rate $421.25 vs PO $375.00, no goods receipt on record, finance controller
4. **Clean match, $10,000 or more**: 50 software licences, $22,000, line manager review
