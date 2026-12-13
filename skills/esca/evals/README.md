# Esca skill eval

Does the skill help an agent work with data larger than its context, and at what cost?
The same tasks run with three arms through `esca-mcp`:

| Arm | What the agent gets |
|---|---|
| `none` | The `esca_*` tools and their descriptions only |
| `condensed` | The short rules `esca-mcp` sends at initialize (`esca_sdk.skill.instructions("direct")`) |
| `full` | `SKILL.md` plus the tools, errors and paths references, as instructions |

## Tasks (`tasks.py`)

Every task is seeded with fixed data and graded against ground truth computed from that data.

| Task | Category | The answer needs |
|---|---|---|
| `aggregate` | large | A filtered count over 30,000 orders |
| `logs` | large | The first ERROR after a marker line, among 60,000 log lines |
| `csv` | large | The highest mean latency per endpoint, over 80,000 CSV rows |
| `nested` | large | A drill-down into services keyed by name |
| `derive` | large | A new ref holding a filtered id list, verified by reading it back |
| `recovery` | large | Recovery from a wrong `#path` given in the prompt |
| `small` | small | A 10-record lookup: the control, where the skill should cost nothing extra |

## Metrics

Each run records:
- **Correct:** graded against ground truth.
- **Tokens:** input tokens billed per run, and the first request's size (the fixed cost of the arm).
- **Tool calls.**
- **Rule violations** found in the transcript:
  - `answered_from_sample`: answered a question about all records without any tool that computes over the full data (rule 1).
  - `paged_instead_of_querying`: more than 8 `esca_peek` calls (rule 2).
  - `repeated_failing_call`: the same failing call more than twice (rule 6).

`report.md` checks the acceptance thresholds of the skill issue.

## Run

```bash
# A broker with /storage/tokens (e.g. jarvis-registry/tests/esca_stack/up.sh) and any OpenAI-compatible model:
export ESCA_BROKER_URL=http://localhost:17700 ESCA_API_KEY=... OPENAI_BASE_URL=... OPENAI_API_KEY=...
uv run skills/esca/evals/run.py --model openai/gpt-oss-120b --runs 5
```

The harness saves the data under a fresh caller scope, and starts `esca-mcp --scope` with
that scope. If the model endpoint can't be reached, a run is repeated rather than counted
as wrong.
