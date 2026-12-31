# 40 — Self-Healing CI Agent

Bounded agentic repair loop: reads CI failure logs, lets the model call repair tools (simulated here), runs simulated tests, and loops up to 8 turns — emitting a structured postmortem on terminal failure.

<picture>
  <source media="(max-width: 767px)" srcset="workflow-phone.svg">
  <img alt="A model picks repair actions for a failed build, one turn at a time, until simulated tests pass or it gives up and writes a postmortem." src="workflow.svg">
</picture>

Builds on [25 OpenRouter ReAct Agent](../25-openrouter-react-agent), [28 Dependency Vulnerability Scanner](../28-dependency-vuln-scanner) and [36 Incident Postmortem Drafter](../36-incident-postmortem-drafter).

## Prerequisites

- **#25** — Manual ReAct loop (bounded reason-act-observe pattern)
- **#28** — Dependency vulnerability scanner (dependency error classification)
- **#36** — Incident postmortem drafter (structured postmortem generation)

## What it does

Each CI failure goes through a tool-calling loop, up to `max_iterations` (8) turns:

1. **Choose**: the LLM reads the log and calls a tool: `apply_dependency_fix`, `apply_env_fix`, `apply_code_patch` or `run_tests`.
2. **Act**: the tool runs and its result goes back to the LLM. The tools are simulated: they change nothing.
3. **Check**: the simulated `run_tests` passes once a dependency fix has been recorded.
4. **Loop or halt**: if the tests pass, the agent returns a healed `HealingResult`. If the turns run out or the LLM stops calling tools, a final LLM call writes a `RepairPostmortem`, attached to an unhealed result.

## Architecture

```
main.py
└── src/workflow.py          # run(failure, max_iterations) -> HealingResult
    ├── _write_postmortem()  # CIFailure + attempts -> RepairPostmortem
    ├── src/tools.py         # simulated tools and their definitions
    ├── src/prompts.py       # HEAL_SYSTEM, POSTMORTEM_SYSTEM
    └── src/schema.py        # CIFailure, RepairAttempt, RepairPostmortem, HealingResult
```

## Framework

Direct OpenAI SDK (`openai` Python package). No LangChain, no LangGraph — the loop is explicit Python.

## Comparable patterns

| Framework | Equivalent construct |
|-----------|----------------------|
| LangGraph | Conditional edges + state machine with a retry counter in graph state |
| LangChain | Agent executor with memory and a custom retry tool |
| CrewAI | Sequential tasks with retry logic wired between crew steps |

## Setup

```bash
pip install openai pydantic python-dotenv
```

Create a `.env` file in this directory:

```
OPENAI_API_KEY=your_openai_key
```

## Usage

```bash
python main.py
```

## Output examples

**Scenario A — resolved (dependency conflict)**

```
============================================================
Scenario A: build / install-dependencies
============================================================
Job:           build
Resolved:      True
Attempts:      1
Final strategy: pin_dependency
```

**Scenario B — terminal failure (flaky test)**

```
============================================================
Scenario B: test / run-unit-tests
============================================================
Job:           test
Resolved:      False
Attempts:      3

--- Postmortem ---
Error type:      flaky
Root cause:      Intermittent network timeout to api.stripe.com exhausts all retries
                 and cannot be resolved by a code-level patch.
Recommended fix: Mock the Stripe HTTP call in CI using responses or pytest-httpserver
                 so the test is no longer network-dependent.
Escalation:      All three retry attempts applied the "retry" strategy but the
                 test continued to fail due to external network instability. A human
                 engineer should introduce a test double for the Stripe API and
                 re-enable the test. Check CI runner outbound firewall rules as a
                 secondary investigation path.

Attempts made: 3
  [1] retry -> fail: Re-run the failing test step without changes
  [2] retry -> fail: Re-run with increased pytest timeout (--timeout=30)
  [3] skip_test -> fail: Mark test as xfail pending network isolation fix
```

## Workbook

Open `self_healing_ci_agent_workbook.ipynb` for an interactive walkthrough.
