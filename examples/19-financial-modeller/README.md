# 19 — Financial Model Builder

Give it a plain-English business description. It extracts the financial assumptions, then runs Python to build a 3-year P&L, free cash flow, and viability check — including DSCR if there's debt.

<picture>
  <source media="(max-width: 767px)" srcset="workflow-phone.svg">
  <img alt="The model reads money assumptions from a business brief, then plain Python works out three years of figures, gives a viability verdict and prints it." src="workflow.svg">
</picture>

[38 Deal Room Analyst](../38-deal-room-analyst) lists this example as a prerequisite.

---

## What it does

You paste in a business brief and get back:

- Year-by-year revenue, gross profit, EBITDA, net income, and free cash flow
- Debt service coverage ratio (if the business carries debt)
- A plain VIABLE / NOT VIABLE verdict, with the concerns listed when it is not viable

---

## How it works

The model reads the brief and extracts typed financial parameters (growth rates, cost ratios, debt service). Python then runs the arithmetic deterministically — no LLM involved in the calculations.

This keeps the numbers accurate. The AI does the reading; Python does the math.

---

## What you'll see

```
============================================================
Business: SaaS startup
============================================================
Viability: VIABLE -- Net income turns positive in year 2; free cash flow positive from year 1.

Year    Revenue        EBITDA    Net Income           FCF
------------------------------------------------------
Y1     $1,200,000    $100,000      $75,000      $315,000
Y2     $1,740,000    $426,000     $319,500      $535,500
Y3     $2,523,000    $873,400     $655,050      $869,050

============================================================
Business: Manufacturing company
============================================================
Viability: NOT VIABLE -- DSCR of 1.18x is below the 1.25x threshold in years 1–2.
DSCR:      1.18x

Year    Revenue        EBITDA    Net Income           FCF
------------------------------------------------------
Y1     $4,500,000    $820,000     $590,400      $390,400
Y2     $5,040,000  $1,008,400     $726,048      $526,048
Y3     $5,644,800  $1,219,936     $878,754      $678,754
```

---

## How to run

```bash
# Requires OPENAI_API_KEY in .env
python examples/19-financial-modeller/main.py
```

---

## Files

```
19-financial-modeller/
  src/schema.py      # FinancialAssumptions, YearlyProjection, FinancialModel
  src/workflow.py    # LLM extraction + Python computation pipeline
  src/agents.py      # The model call that reads the assumptions
  src/prompts.py     # Instructions for reading the brief
  src/calculator.py  # The arithmetic and the verdict
  main.py            # 2 business briefs (SaaS startup, manufacturing company)
  README.md
```
