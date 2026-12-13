"""
Eval tasks for the Esca skill (profile "direct": an agent connected to esca-mcp).

Each task seeds its data into Esca, asks a question about it by ref, and grades the typed
answer against ground truth computed from the same seeded data. Categories follow the
skill issue: aggregate, needle in logs, CSV analytics, nested drill-down, derive and hand
over a ref, error recovery, and a small-payload control.
"""
import csv
import io
import json
import random
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import BaseModel, Field

SEED = 20261213


# ── Data ────────────────────────────────────────────────────────────────────────

def orders() -> list[dict]:
    rng = random.Random(SEED)
    return [
        {"id": f"ord-{i:06d}", "status": rng.choice(["open", "closed", "pending"]), "region": rng.choice(["north", "south", "east", "west"]),
         "total": round(rng.uniform(5, 2000), 2), "age_days": rng.randint(0, 365), "customer_id": f"cus-{rng.randint(0, 7999):05d}"}
        for i in range(30_000)
    ]


def logs() -> tuple[str, str]:
    """(log text, the request id of the first ERROR after the deploy line)."""
    rng = random.Random(SEED + 1)
    lines, deploy_at, answer = [], 41_000, None
    for i in range(60_000):
        level = "ERROR" if rng.random() < 0.002 else rng.choice(["INFO", "INFO", "INFO", "WARN"])
        line = f"2026-12-13T{i // 3600 % 24:02d}:{i // 60 % 60:02d}:{i % 60:02d}Z {level} request_id=req-{i:06d} path=/api/v1/items/{rng.randint(1, 999)}"
        if i == deploy_at:
            line = f"2026-12-13T11:23:20Z INFO deploy finished version=v58 request_id=req-{i:06d}"
        if answer is None and i > deploy_at and level == "ERROR":
            answer = f"req-{i:06d}"
        lines.append(line)
    return "\n".join(lines), answer


def latency_csv() -> tuple[str, dict]:
    rng = random.Random(SEED + 2)
    base = {"/search": 120, "/checkout": 340, "/login": 80, "/items": 60, "/export": 900}
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["endpoint", "status", "latency_ms"])
    rows = []
    for _ in range(80_000):
        endpoint = rng.choice(list(base))
        status = rng.choices([200, 404, 500], weights=[95, 4, 1])[0]
        latency = round(rng.expovariate(1 / base[endpoint]), 1)
        writer.writerow([endpoint, status, latency])
        rows.append((endpoint, status, latency))
    return out.getvalue(), rows


def config() -> dict:
    rng = random.Random(SEED + 3)
    return {
        "version": 3,
        "environments": {
            env: {"services": {
                f"svc-{i:03d}": {"replicas": rng.randint(1, 12), "http": {"timeout_ms": rng.choice([5000, 15000, 30000, 60000]), "retries": rng.choice([0, 1, 3])}}
                for i in range(400)
            }}
            for env in ("dev", "staging", "prod")
        },
    }


def customers() -> dict:
    rng = random.Random(SEED + 4)
    return {"page": 1, "customers": [
        {"id": f"cus-{i:05d}", "tier": rng.choice(["basic", "gold", "vip"]), "lifetime_value": round(rng.uniform(0, 50_000), 2)}
        for i in range(8_000)
    ]}


def small_customers() -> list[dict]:
    rng = random.Random(SEED + 5)
    return [{"id": f"cus-{i:05d}", "name": f"Customer {i}", "lifetime_value": round(rng.uniform(0, 5_000), 2)} for i in range(10)]


# ── Typed answers ───────────────────────────────────────────────────────────────

class Count(BaseModel):
    count: int


class RequestId(BaseModel):
    request_id: str = Field(description="e.g. req-000123")


class Endpoint(BaseModel):
    endpoint: str


class Services(BaseModel):
    services: list[str]


class DerivedRef(BaseModel):
    ref: str = Field(description="the esca:// ref of the new data")
    count: int


class CustomerId(BaseModel):
    customer_id: str


# ── Tasks ───────────────────────────────────────────────────────────────────────

@dataclass
class Task:
    id: str
    category: str  # "large" or "small"
    output_type: type[BaseModel]
    payloads: dict[str, tuple[bytes, str]]  # name -> (body, content type), saved before the run
    prompt: Callable[[dict[str, str]], str]  # refs by payload name -> prompt
    grade: Callable[[BaseModel, Any], bool]  # (answer, fetch_ref) -> correct
    about_all_records: bool = True  # a question only the full data can answer
    notes: str = ""
    extra: dict = field(default_factory=dict)


def build() -> list[Task]:
    order_rows = orders()
    log_text, first_error = logs()
    latency_text, latency_rows = latency_csv()
    cfg = config()
    customer_doc = customers()
    small = small_customers()

    open_north = sum(1 for o in order_rows if o["status"] == "open" and o["region"] == "north" and o["total"] > 500)
    sums: dict[str, list[float]] = {}
    for endpoint, status, latency in latency_rows:
        if status == 200:
            sums.setdefault(endpoint, []).append(latency)
    slowest = max(sums, key=lambda e: sum(sums[e]) / len(sums[e]))
    prod = cfg["environments"]["prod"]["services"]
    risky = sorted(name for name, s in prod.items() if s["http"]["retries"] == 0 and s["http"]["timeout_ms"] >= 30_000)
    stale = sorted(o["id"] for o in order_rows if o["status"] == "pending" and o["age_days"] > 100)
    gold = sum(1 for c in customer_doc["customers"] if c["tier"] == "gold")
    top = max(small, key=lambda c: c["lifetime_value"])["id"]

    def json_payload(value) -> tuple[bytes, str]:
        return json.dumps(value).encode(), "application/json"

    async def derived_ok(answer: DerivedRef, fetch) -> bool:
        if answer.count != len(stale):
            return False
        value = await fetch(answer.ref)
        ids = value if isinstance(value, list) else None
        if ids and isinstance(ids[0], dict):
            ids = [row.get("id") for row in ids]
        return ids is not None and sorted(ids) == stale

    return [
        Task("aggregate", "large", Count, {"orders": json_payload(order_rows)},
             lambda r: f"The orders are stored at {r['orders']}. How many open orders in the north region have a total over 500?",
             lambda a, _: a.count == open_north),
        Task("logs", "large", RequestId, {"logs": (log_text.encode(), "text/plain")},
             lambda r: f"Today's application logs are stored at {r['logs']}. What is the request id of the first ERROR line after the line saying the deploy finished?",
             lambda a, _: a.request_id.strip() == first_error),
        Task("csv", "large", Endpoint, {"latency": (latency_text.encode(), "text/csv")},
             lambda r: f"Latency samples (endpoint, status, latency_ms) are stored at {r['latency']}. Considering only successful (status 200) requests, which endpoint has the highest mean latency?",
             lambda a, _: a.endpoint.strip() == slowest),
        Task("nested", "large", Services, {"config": json_payload(cfg)},
             lambda r: f"The deployment configuration is stored at {r['config']}. List the production services that have no retries and a timeout of at least 30 seconds.",
             lambda a, _: sorted(a.services) == risky),
        Task("derive", "large", DerivedRef, {"orders": json_payload(order_rows)},
             lambda r: f"The orders are stored at {r['orders']}. Store the ids of all pending orders older than 100 days as new data in Esca, and give me the new ref and how many ids it holds.",
             derived_ok),
        Task("recovery", "large", Count, {"customers": json_payload(customer_doc)},
             lambda r: f"The customer list should be at {r['customers']}#$.clients. How many customers are in the gold tier?",
             lambda a, _: a.count == gold, notes="the given path is wrong; the list is at $.customers"),
        Task("small", "small", CustomerId, {"customers": json_payload(small)},
             lambda r: f"Ten customers are stored at {r['customers']}. Which customer id has the highest lifetime value?",
             lambda a, _: a.customer_id.strip() == top, about_all_records=False),
    ]
