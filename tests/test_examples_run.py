"""Every main.py, demo.py and workbook linked from the README runs to the end, set up as the README says.

The key sits only in a .env file and every API is faked, so this needs no key and no network.
Install and other shell lines in a workbook are skipped.
"""
import contextlib
import io
import multiprocessing
import os
import re
import shutil
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import fake_services
import pytest

ROOT = Path(__file__).resolve().parent.parent
KEYS = ["OPENAI_API_KEY", "OPENROUTER_API_KEY", "NEWSAPI_KEY"]
SCRIPTS = sorted(
    str(p.relative_to(ROOT)) for n in ("main.py", "demo.py") for p in ROOT.glob(f"examples/*/{n}")
)
LINKED = r"blob/main/(examples/[^)]+\.ipynb)"
SCRIPTS += sorted(set(re.findall(LINKED, (ROOT / "README.md").read_text())))
ARGUMENTS = {"examples/31-news-sentiment-monitor/main.py": ["OpenAI"]}  # as in its README
# These examples carry on without their public data, so check that it reached the model.
FETCHED = {
    "examples/29-sec-esg-extractor/": ["Filing year: 2024", "climate, governance and human capital."],
    "examples/30-supplier-risk-scorer/": [
        '"political_stability": 0.022', '"rule_of_law": -0.429', '"control_of_corruption": 0.071',
        '"regulatory_quality": -0.111', '"data_year": 2025'],
}
# Loaded once and shared by every run, which keeps the whole test under a minute.
SLOW_IMPORTS = ["gradio", "langchain_openai", "langgraph.prebuilt", "pydantic_ai.models.openai"]
PARALLEL = 4
TIMEOUT_SECONDS = 120


def run_script(copy: Path, script: str) -> tuple[str, str, str]:
    """Run one script in this fresh process. Returns (traceback or '', stdout, stderr)."""
    for key in KEYS:
        os.environ.pop(key, None)
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    os.environ["NO_PROXY"] = "*"  # macOS crashes if a forked process looks up system proxies
    os.chdir(copy)
    out, err, crash = io.StringIO(), io.StringIO(), ""
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            fake_services.main(script, *ARGUMENTS.get(script, []))
        except BaseException:  # SystemExit from an example is a failure too
            crash = traceback.format_exc()
    return crash, out.getvalue(), err.getvalue()


@pytest.fixture(scope="session")
def results(tmp_path_factory) -> dict:
    copy = tmp_path_factory.mktemp("repo")
    shutil.copytree(ROOT / "examples", copy / "examples", ignore=shutil.ignore_patterns(".env"))
    (copy / "agent-use-cases").symlink_to(copy)  # where a workbook's "git clone" would land on Colab
    (copy / ".env").write_text("".join(f"{k}=fake-key\n" for k in KEYS))
    context = multiprocessing.get_context("forkserver")
    context.set_forkserver_preload(SLOW_IMPORTS)
    with ProcessPoolExecutor(PARALLEL, mp_context=context, max_tasks_per_child=1) as pool:
        futures = {s: pool.submit(run_script, copy, s) for s in SCRIPTS}
        return {s: f.result(timeout=TIMEOUT_SECONDS) for s, f in futures.items()}


@pytest.mark.parametrize("script", SCRIPTS)
def test_example_runs(results, script):
    crash, out, err = results[script]
    assert not crash, crash[-3000:]
    assert fake_services.REFUSED not in err, err[-3000:]
    assert fake_services.ANSWERED in err, f"No model call was made\n{out[-3000:]}"
    for value in next((v for folder, v in FETCHED.items() if script.startswith(folder)), []):
        assert value in err, f"The model never got {value}"
