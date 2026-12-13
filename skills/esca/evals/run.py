# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[mcp,openai]>=1.100,<2", "httpx"]
# ///
"""
Eval of the Esca skill: the same tasks with no skill, the condensed skill (esca-mcp's
initialize instructions) and the full skill (SKILL.md + references), against a real
broker and a real model, through esca-mcp acting as one caller scope.

    export ESCA_BROKER_URL=http://localhost:17700 ESCA_API_KEY=...     # a running broker
    export OPENAI_BASE_URL=... OPENAI_API_KEY=...                       # any OpenAI-compatible model
    uv run skills/esca/evals/run.py --model openai/gpt-oss-120b --runs 5

Writes skills/esca/evals/results/<timestamp>/{results.jsonl, report.md}. See README.md.
"""
import argparse
import asyncio
import inspect
import json
import os
import socket
import subprocess
import sys
import time
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx
from pydantic_ai import capture_run_messages
from pydantic_ai.exceptions import ModelAPIError
from pydantic_ai.messages import ModelRequest, ModelResponse, RetryPromptPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.usage import UsageLimits

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "examples"))

from pydantic_ai_agent import esca_agent  # noqa: E402
from tasks import Task, build  # noqa: E402

ARMS = ("none", "condensed", "full")
SYSTEM = "You are a data assistant. Use the tools to answer; never guess. Give exact answers."
# Tools that compute over the full data rather than a sample of it.
FULL_DATA_TOOLS = {"esca_query", "esca_search", "esca_describe", "esca_transform", "esca_patch"}
PAGING_LIMIT = 8  # more esca_peek calls than this in one run counts as paging instead of querying


class Broker:
    """The data an eval run reads, saved under one caller scope (the scope esca-mcp runs as)."""

    def __init__(self, url: str, api_key: str, scope: str):
        self.url, self.api_key, self.scope = url.rstrip("/"), api_key, scope
        self.http = httpx.AsyncClient(base_url=self.url, timeout=120)
        self.token: str | None = None

    async def _auth(self) -> dict:
        if self.token is None:
            response = await self.http.post("/storage/tokens", json={"scope": self.scope, "ttl_seconds": 86_400},
                                            headers={"Authorization": f"Bearer {self.api_key}"})
            response.raise_for_status()
            self.token = response.json()["token"]
        return {"Authorization": f"Bearer {self.token}"}

    async def save(self, body: bytes, content_type: str) -> str:
        response = await self.http.post("/storage/save", content=body, headers={**await self._auth(), "Content-Type": content_type, "X-Esca-TTL-Seconds": "86400"})
        response.raise_for_status()
        return f"esca://{response.json()['esca_id']}"

    async def fetch(self, ref: str):
        esca_id, _, path = ref.removeprefix("esca://").partition("#")
        response = await self.http.post(f"/storage/{esca_id}/select", json={"path": path or "$", "max_bytes": 50_000_000}, headers=await self._auth())
        return response.json()["value"] if response.status_code == 200 else None


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_esca_mcp(scope: str) -> tuple[subprocess.Popen, str]:
    port = _free_port()
    process = subprocess.Popen(
        ["uv", "run", "--project", str(REPO), "esca-mcp", "--transport", "streamable-http", "--port", str(port), "--scope", scope],
        env=os.environ.copy(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(120):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return process, f"http://127.0.0.1:{port}/mcp"
        except OSError:
            if process.poll() is not None:
                raise RuntimeError("esca-mcp exited at startup")
            time.sleep(0.5)
    process.kill()
    raise RuntimeError("esca-mcp did not start")


def measure(messages: list) -> dict:
    record = {"requests": 0, "input_tokens": 0, "first_request_tokens": 0, "peak_input_tokens": 0, "tool_calls": Counter(), "failed_calls": Counter()}
    names: dict[str, tuple[str, str]] = {}
    for message in messages:
        if isinstance(message, ModelResponse):
            record["requests"] += 1
            tokens = message.usage.input_tokens or 0
            record["input_tokens"] += tokens
            record["peak_input_tokens"] = max(record["peak_input_tokens"], tokens)
            if record["requests"] == 1:
                record["first_request_tokens"] = tokens
            for part in message.parts:
                if isinstance(part, ToolCallPart):
                    record["tool_calls"][part.tool_name] += 1
                    names[part.tool_call_id] = (part.tool_name, json.dumps(part.args_as_dict(), sort_keys=True))
        elif isinstance(message, ModelRequest):
            for part in message.parts:
                if isinstance(part, RetryPromptPart) and part.tool_call_id in names:
                    record["failed_calls"][names[part.tool_call_id]] += 1
                elif isinstance(part, ToolReturnPart) and '"kind": "esca_error"' in str(part.content) and part.tool_call_id in names:
                    record["failed_calls"][names[part.tool_call_id]] += 1
    return record


def violations(task: Task, record: dict, answered: bool) -> list[str]:
    """Rule violations visible in the transcript (skill hard rules 1, 2 and 6)."""
    found = []
    used_full_data = any(record["tool_calls"].get(name) for name in FULL_DATA_TOOLS)
    if answered and task.about_all_records and not used_full_data:
        found.append("answered_from_sample")  # rule 1: a count/total/"which" over all records, from a sample
    if record["tool_calls"].get("esca_peek", 0) > PAGING_LIMIT:
        found.append("paged_instead_of_querying")  # rule 2
    if any(count > 2 for count in record["failed_calls"].values()):
        found.append("repeated_failing_call")  # rule 6
    return found


async def run_once(task: Task, arm: str, refs: dict, model, url: str, broker: Broker) -> dict:
    agent = esca_agent(model, url, skill=arm, output_type=task.output_type, instructions=SYSTEM, retries=3)
    started = time.monotonic()
    result = {"task": task.id, "category": task.category, "arm": arm, "correct": False, "error": None}
    with capture_run_messages() as messages:
        try:
            async with agent:
                output = (await agent.run(task.prompt(refs), usage_limits=UsageLimits(request_limit=30))).output
            graded = task.grade(output, broker.fetch)
            result["correct"] = bool(await graded if inspect.isawaitable(graded) else graded)
            result["answer"] = output.model_dump()
        except Exception as exc:  # noqa: BLE001 - every failure is a measured outcome
            result["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
    record = measure(messages)
    result.update({k: v for k, v in record.items() if k not in ("tool_calls", "failed_calls")})
    result["tool_calls"] = dict(record["tool_calls"])
    result["violations"] = violations(task, record, answered="answer" in result)
    result["seconds"] = round(time.monotonic() - started, 1)
    return result


def _unreachable(result: dict) -> bool:
    return bool(result["error"]) and result["error"].startswith(ModelAPIError.__name__) and "Connection" in result["error"]


def report(rows: list[dict], meta: dict) -> str:
    by = defaultdict(list)
    for row in rows:
        by[(row["category"], row["arm"])].append(row)
        by[(row["task"], row["arm"])].append(row)

    def stats(runs):
        n = len(runs)
        mean = lambda key: sum(r[key] for r in runs) / n  # noqa: E731
        return {
            "n": n, "success": sum(r["correct"] for r in runs) / n, "input_tokens": mean("input_tokens"),
            "first_request_tokens": mean("first_request_tokens"), "tool_calls": sum(sum(r["tool_calls"].values()) for r in runs) / n,
            "from_sample": sum("answered_from_sample" in r["violations"] for r in runs) / n,
            "violations": sum(len(r["violations"]) for r in runs) / n,
        }

    lines = ["# Esca skill eval\n", f"- Model `{meta['model']}`, {meta['runs']} runs per task and arm, {meta['started_at']}",
             f"- Esca `{meta['esca_commit']}`; arms: none / condensed (esca-mcp initialize instructions) / full (SKILL.md + references)", "",
             "| Scope | Arm | Success | Input tokens | First request | Tool calls | Answered from a sample | Violations per run |",
             "|---|---|---|---|---|---|---|---|"]
    keys = ["large", "small", *sorted({r["task"] for r in rows} - {"large", "small"})]  # the "small" task is also its category
    summary = {}
    for key in keys:
        for arm in ARMS:
            runs = by.get((key, arm))
            if not runs:
                continue
            s = summary.setdefault(key, {})[arm] = stats(runs)
            lines.append(f"| {key} | {arm} | {s['success']:.0%} | {s['input_tokens']:,.0f} | {s['first_request_tokens']:,.0f} | {s['tool_calls']:.1f} | {s['from_sample']:.0%} | {s['violations']:.2f} |")
    large, small = summary.get("large", {}), summary.get("small", {})
    if large.get("none") and large.get("full") and small.get("none") and small.get("full"):
        gain = large["full"]["success"] - large["none"]["success"]
        cut = 1 - large["full"]["violations"] / large["none"]["violations"] if large["none"]["violations"] else None
        first = small["full"]["first_request_tokens"] / small["none"]["first_request_tokens"] - 1
        lines += ["", "## Acceptance (skill issue)", "", "| Criterion | Measured | Verdict |", "|---|---|---|",
                  f"| Full vs none: ≥ +25 pp success on large-data tasks | {large['none']['success']:.0%} → {large['full']['success']:.0%} ({gain * 100:+.0f} pp) | {'✅' if gain >= 0.25 else '❌'} |",
                  f"| Answered from a sample ≤ 2% with the full skill | {large['full']['from_sample']:.0%} | {'✅' if large['full']['from_sample'] <= 0.02 else '❌'} |",
                  f"| Rule violations reduced ≥ 80% vs none | {large['none']['violations']:.2f} → {large['full']['violations']:.2f} per run" + (f" ({cut:.0%} fewer)" if cut is not None else "") + f" | {'✅' if cut is not None and cut >= 0.8 else '⚠️ none to reduce' if cut is None else '❌'} |",
                  f"| Small control: success within ±2% | {small['none']['success']:.0%} → {small['full']['success']:.0%} | {'✅' if abs(small['full']['success'] - small['none']['success']) <= 0.02 else '❌'} |",
                  f"| Small control: first-request tokens within ±2% | {small['none']['first_request_tokens']:,.0f} → {small['full']['first_request_tokens']:,.0f} ({first:+.0%}) | {'✅' if abs(first) <= 0.02 else '❌'} |"]
    lines += ["", "## Runs", "", "| Task | Arm | Correct | Requests | Input tokens | Tool calls | Violations | Error |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        calls = ", ".join(f"{k}×{v}" for k, v in sorted(r["tool_calls"].items())) or "–"
        lines.append(f"| {r['task']} | {r['arm']} | {'✅' if r['correct'] else '❌'} | {r['requests']} | {r['input_tokens']:,} | {calls} | {', '.join(r['violations']) or '–'} | {(r['error'] or '–')[:80]} |")
    return "\n".join(lines) + "\n"


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--arms", default=",".join(ARMS))
    parser.add_argument("--tasks", default=None, help="comma-separated task ids (default: all)")
    args = parser.parse_args()

    model = OpenAIChatModel(args.model, provider=OpenAIProvider(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"]))
    scope = f"eval:{uuid.uuid4().hex[:12]}"
    broker = Broker(os.environ["ESCA_BROKER_URL"], os.environ["ESCA_API_KEY"], scope)
    tasks = [t for t in build() if not args.tasks or t.id in args.tasks.split(",")]
    refs = {t.id: {name: await broker.save(body, content_type) for name, (body, content_type) in t.payloads.items()} for t in tasks}

    out = HERE / "results" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True)
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    meta = {"model": args.model, "runs": args.runs, "started_at": datetime.now(timezone.utc).isoformat(), "esca_commit": commit, "scope": scope}
    process, url = start_esca_mcp(scope)
    rows = []
    try:
        with open(out / "results.jsonl", "w") as sink:
            for task in tasks:
                for run in range(1, args.runs + 1):
                    for arm in args.arms.split(","):
                        for wait in (15, 60, 180, None):  # an unreachable model says nothing about the skill
                            row = await run_once(task, arm, refs[task.id], model, url, broker)
                            if not _unreachable(row) or wait is None:
                                break
                            print(f"  model unreachable; repeating in {wait}s", flush=True)
                            await asyncio.sleep(wait)
                        if _unreachable(row):
                            raise SystemExit("model endpoint unreachable; stopping")
                        row["run"] = run
                        rows.append(row)
                        sink.write(json.dumps(row) + "\n")
                        sink.flush()
                        print(f"{task.id:10s} {arm:9s} run={run} correct={row['correct']!s:5s} requests={row['requests']:2d} in={row['input_tokens']:>8,} {','.join(row['violations'])} {row['error'] or ''}", flush=True)
    finally:
        process.terminate()
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    (out / "report.md").write_text(report(rows, meta))
    print(out / "report.md")


if __name__ == "__main__":
    asyncio.run(main())
