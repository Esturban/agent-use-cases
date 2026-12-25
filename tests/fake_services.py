"""Offline stand-ins for the model APIs and public data APIs the examples call.

Answers at the HTTP layer, so the real openai, langchain, langgraph and pydantic-ai code runs.
Usage: python tests/fake_services.py examples/1-basic-react-agent/main.py [arguments]
"""
import ast
import asyncio
import gzip
import importlib
import inspect
import io
import json
import os
import re
import runpy
import socket
import subprocess
import sys
import types
import urllib.request
from pathlib import Path

REFUSED = "FAKE API REFUSED"
ANSWERED = "FAKE API ANSWERED"
OPENAI_HOST, OPENROUTER_HOST = "api.openai.com", "openrouter.ai"


# --- valid answers from a JSON schema ---------------------------------------------------------

def sample(schema: dict, defs: dict, seen: dict, name: str = "") -> object:
    """Return a small valid value. Repeats a field from the request (say an id) when it was sent."""
    if "$ref" in schema:
        return sample(defs[schema["$ref"].split("/")[-1]], defs, seen, name)
    if "const" in schema:
        return schema["const"]
    if "enum" in schema:
        return schema["enum"][0]
    options = schema.get("anyOf") or schema.get("oneOf") or schema.get("allOf")
    if options:
        option = next((o for o in options if o.get("type") != "null"), options[0])
        return sample(option, defs, seen, name)
    kind = schema.get("type")
    if isinstance(kind, list):
        kind = kind[0]
    if kind == "object" or "properties" in schema:
        return {k: sample(v, defs, seen, k) for k, v in schema.get("properties", {}).items()}
    if kind == "array":
        return [sample(schema.get("items", {}), defs, seen, name)
                for _ in range(max(1, schema.get("minItems", 1)))]
    if kind in ("number", "integer"):
        return sample_number(schema, kind)
    if kind == "boolean":
        return True
    if name in seen:
        return seen[name]
    if "date" in name or "YYYY-MM-DD" in schema.get("description", ""):
        return "2025-01-31"
    return f"sample {name}".strip().ljust(schema.get("minLength", 0), ".")


def sample_number(schema: dict, kind: str) -> float | int:
    low = schema.get("minimum", schema.get("exclusiveMinimum"))
    high = schema.get("maximum", schema.get("exclusiveMaximum"))
    if low is None:
        value = 1 if high is None else min(1, high)
    elif high is None:
        value = low + 1
    else:
        value = (low + high) / 2
    return int(value) if kind == "integer" else float(value)


def strict_errors(schema: object, path: str = "schema") -> list[str]:
    """OpenAI's rules for strict schemas: closed objects, every field required, no defaults."""
    if isinstance(schema, list):
        return [e for i, s in enumerate(schema) for e in strict_errors(s, f"{path}[{i}]")]
    if not isinstance(schema, dict):
        return []
    errors = []
    if "$ref" in schema and len(schema) > 1:
        errors.append(f"{path}: '$ref' cannot have other keywords next to it")
    if "default" in schema and not path.endswith(".properties"):
        errors.append(f"{path}: 'default' is not permitted")
    if schema.get("type") == "object":
        if schema.get("additionalProperties") is not False:
            errors.append(f"{path}: 'additionalProperties' is required to be false")
        missing = set(schema.get("properties", {})) - set(schema.get("required", []))
        if missing:
            errors.append(f"{path}: 'required' must list every field, missing {sorted(missing)}")
    return errors + [e for k, v in schema.items() for e in strict_errors(v, f"{path}.{k}")]


# --- chat completions -------------------------------------------------------------------------

def tool_calls(body: dict) -> list[dict]:
    """Call every offered tool once, then stop, unless the request forces a tool."""
    choice = body.get("tool_choice", "auto")
    answered = any(m["role"] == "tool" for m in body["messages"])
    if not body.get("tools") or choice == "none" or (choice == "auto" and answered):
        return []
    forced = choice["function"]["name"] if isinstance(choice, dict) else None
    functions = [t["function"] for t in body["tools"]]
    return [
        {"id": f"call_{i}", "type": "function",
         "function": {"name": f["name"],
                      "arguments": json.dumps(answer_schema(f["parameters"], body))}}
        for i, f in enumerate(functions) if forced in (None, f["name"])
    ]


def answer_schema(schema: dict, body: dict) -> object:
    sent = "".join(str(m.get("content")) for m in body["messages"])
    seen = dict(re.findall(r'"(\w+)": ?"([^"\\]+)"', sent))
    return sample(schema, schema.get("$defs", schema.get("definitions", {})), seen)


def refusal(body: dict) -> str | None:
    """Return why the real API would answer 400, or None."""
    wanted = [body.get("response_format", {}).get("json_schema")]
    wanted += [t["function"] for t in body.get("tools", [])]
    for item in filter(None, wanted):
        schema = item.get("schema", item.get("parameters"))
        errors = strict_errors(schema) if item.get("strict") else []
        if errors:
            return f"Invalid schema for {item['name']}: {errors[0]}"
    if body.get("response_format", {}).get("type") == "json_object":
        if "json" not in json.dumps(body["messages"]).lower():
            return "'messages' must contain the word 'json' to use json_object"
    return None


def chat(body: dict) -> tuple[int, dict]:
    problem = refusal(body)
    if problem:
        print(f"{REFUSED}: {problem}", file=sys.stderr)
        return 400, {"error": {"message": problem, "type": "invalid_request_error"}}
    print(ANSWERED, *(m.get("content") for m in body["messages"]), file=sys.stderr)
    calls = tool_calls(body)
    message = {"role": "assistant", "content": None if calls else "Sample answer."}
    if calls:
        message["tool_calls"] = calls
    elif body.get("response_format", {}).get("type") == "json_schema":
        schema = body["response_format"]["json_schema"]["schema"]
        message["content"] = json.dumps(answer_schema(schema, body))
    elif body.get("response_format", {}).get("type") == "json_object":
        message["content"] = "{}"
    return 200, {
        "id": "fake", "object": "chat.completion", "created": 0, "model": body["model"],
        "choices": [{"index": 0, "message": message, "logprobs": None,
                     "finish_reason": "tool_calls" if calls else "stop"}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }


# --- public data APIs -------------------------------------------------------------------------

FILING = "<html><body>Risk factors: climate, governance and human capital.</body></html>"


def governance(code: str, value: float) -> list:
    return [{"page": 1, "pages": 1, "per_page": 1, "total": 1}, [{
        "indicator": {"id": code}, "countryiso3code": "CHN", "date": "2025", "value": value}]]


# The first key found in the URL answers, in the shape the real service used in December 2026.
DATA = {
    "api.osv.dev": {"vulns": [{
        "id": "GHSA-fake", "summary": "Sample flaw", "aliases": ["CVE-2023-0001"],
        "affected": [{"database_specific": {"severity": "HIGH"},
                      "ranges": [{"events": [{"introduced": "0"}, {"fixed": "9.9.9"}]}]}]}]},
    "company_tickers.json": {str(i): {"cik_str": 320193 + i, "ticker": t, "title": t}
                             for i, t in enumerate(["AAPL", "MSFT", "CVX", "TSLA", "GOOGL"])},
    "data.sec.gov/submissions": {"name": "Sample Corp", "filings": {"recent": {
        "form": ["10-K"], "accessionNumber": ["0000320193-24-000123"],
        "filingDate": ["2024-11-01"]}}},
    "/index.json": {"directory": {"item": [
        {"name": "0000320193-24-000123-index-headers.html", "size": ""},
        {"name": "exhibit-21.htm", "size": "900"}, {"name": "sample-20240930.htm", "size": "9000"}]}},
    "-index.json": {},  # answers, but has no file list
    "exhibit-21.htm": "<html><body>List of subsidiaries.</body></html>",
    "sample-20240930.htm": FILING,
    **{f"/GOV_WGI_{code}.EST": governance(f"GOV_WGI_{code}.EST", value) for code, value in
       {"PV": 0.022475, "RL": -0.4292116, "CC": 0.0709491, "RQ": -0.1107931}.items()},
    "api.worldbank.org": [{"message": [{"id": "175", "key": "Invalid format", "value":
                           "The indicator was not found. It may have been deleted or archived."}]}],
    "newsapi.org": {"status": "ok", "articles": [{
        "title": "Sample headline", "description": "Sample text", "source": {"name": "Sample"},
        "url": "https://example.com", "publishedAt": "2025-01-31T00:00:00Z", "content": "Text"}]},
    "clinicaltrials.gov": {"studies": [{"protocolSection": {
        "identificationModule": {"nctId": "NCT00000001", "briefTitle": "Sample trial"},
        "statusModule": {"overallStatus": "RECRUITING"},
        "designModule": {"phases": ["PHASE2"]},
        "eligibilityModule": {"eligibilityCriteria": "Adults"}}}]},
}


def reply(url: str, headers: dict, body: bytes | None) -> tuple[int, dict, bytes]:
    """Answer one request the way the real service would."""
    if OPENAI_HOST in url or OPENROUTER_HOST in url:
        if not url.endswith("/chat/completions"):
            raise RuntimeError(f"No fake for {url}")
        status, data = chat(json.loads(body))
        return status, {"content-type": "application/json"}, json.dumps(data).encode()
    for part, data in DATA.items():
        if part in url:
            raw = (data if isinstance(data, str) else json.dumps(data)).encode()
            if "gzip" in {k.lower(): v for k, v in headers.items()}.get("accept-encoding", ""):
                return 200, {"content-encoding": "gzip"}, gzip.compress(raw)
            return 200, {}, raw
    raise RuntimeError(f"No fake for {url}")


# --- patches ----------------------------------------------------------------------------------

def patch_httpx(name: str) -> None:
    try:
        lib = importlib.import_module(name)
    except ImportError:
        return

    def answer(request, body):
        status, headers, raw = reply(str(request.url), dict(request.headers), body)
        return lib.Response(status, headers=headers, content=raw, request=request)

    async def answer_async(self, request):
        return answer(request, await request.aread())

    lib.HTTPTransport.handle_request = lambda self, request: answer(request, request.read())
    lib.AsyncHTTPTransport.handle_async_request = answer_async


def patch_requests() -> None:
    import requests

    def send(self, request, **kwargs):
        response = requests.Response()
        response.status_code, _, response._content = reply(request.url, {}, request.body)
        response.url, response.request = request.url, request
        return response

    requests.Session.send = send


def patch_urllib() -> None:
    def urlopen(request, *args, **kwargs):
        _, headers, raw = reply(request.full_url, request.headers, request.data)
        response = io.BytesIO(raw)
        response.headers = headers
        return response

    urllib.request.urlopen = urlopen


def patch_sockets() -> None:
    def refuse(self, address):
        raise RuntimeError(f"Network call in an offline test: {address}")

    socket.socket.connect = refuse


def patch_subprocess() -> None:
    """Never start a real process: skip the workbooks' pip installs and refuse anything else."""
    class Popen(subprocess.Popen):
        def __init__(self, command, *args, **kwargs):
            raise RuntimeError(f"Process started in an offline test: {command}")

    def run(command, *args, **kwargs):
        if "pip" in command and "install" in command:
            return subprocess.CompletedProcess(command, 0, "", "")
        raise RuntimeError(f"Process started in an offline test: {command}")

    subprocess.Popen, subprocess.run = Popen, run
    subprocess.check_call = lambda command, **kwargs: run(command).returncode
    os.system = run


def patch_gradio() -> None:
    """launch() clicks every button once, with the first sample input, instead of serving."""
    import gradio as gr
    from gradio.helpers import Examples

    samples, original = [], Examples.__init__

    def record(self, examples, inputs, *args, **kwargs):
        samples.append((examples[0], inputs))
        original(self, examples, inputs, *args, **kwargs)

    def launch(self, *args, **kwargs):
        values = {}
        for row, inputs in samples:
            inputs = inputs if isinstance(inputs, (list, tuple)) else [inputs]
            row = row if isinstance(row, (list, tuple)) else [row]
            values.update({c._id: v for c, v in zip(inputs, row)})
        for event in self.fns.values():
            if getattr(event.fn, "__module__", None) != "__main__":
                continue
            args = [values.get(c._id, getattr(c, "value", None)) for c in event.inputs]
            args = ["Sample text" if isinstance(c, gr.Textbox) and not a else a
                    for c, a in zip(event.inputs, args)]
            print(f"click {event.fn.__name__}")
            out = event.fn(*args)
            out = out if len(event.outputs) > 1 else [out]
            values.update({c._id: v for c, v in zip(event.outputs, out)})
            print(out)

    Examples.__init__, gr.Blocks.launch = record, launch


def patch_colab() -> None:
    """Colab hands out keys through google.colab.userdata, so give workbooks the same module."""
    colab = types.ModuleType("google.colab")
    colab.userdata = types.SimpleNamespace(get=lambda name: "fake-key")
    google = sys.modules.setdefault("google", types.ModuleType("google"))
    google.colab = sys.modules["google.colab"] = colab


async def run_workbook(path: str) -> None:
    """Run the code cells in order in one namespace, inside a running event loop like Colab."""
    module = sys.modules["__main__"] = types.ModuleType("__main__")
    cells = json.loads(Path(path).read_text())["cells"]
    for number, cell in enumerate(cells):
        lines = "".join(cell["source"]).splitlines()
        if cell["cell_type"] != "code" or any(line.startswith("%%") for line in lines):
            continue
        source = "\n".join(re.sub(r"^(\s*)[%!].*", r"\1pass", re.sub(r"%cd (\S+)", r"__import__('os').chdir('\1')", line)) for line in lines)
        code = compile(source, f"{path} cell {number}", "exec", ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        result = eval(code, module.__dict__)  # noqa: S307
        if inspect.iscoroutine(result):
            await result


def main(script: str, *arguments: str) -> None:
    patch_httpx("httpx")
    patch_httpx("httpx2")
    patch_requests()
    patch_urllib()
    patch_sockets()
    patch_subprocess()
    if Path(script).name == "demo.py":
        patch_gradio()
    if script.endswith(".ipynb"):
        patch_colab()
        sys.path[0] = ""
        asyncio.run(run_workbook(script))
        return
    sys.argv = [script, *arguments]
    sys.path[0] = str(Path(script).resolve().parent)
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main(*sys.argv[1:])
