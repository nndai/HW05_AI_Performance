---
name: perf-testing-workflow
description: End-to-end reusable performance testing and raw JMeter .jtl log analysis workflow for REST backend APIs. Guides an agent through SUT discovery, data-driven CSV & Load/Stress/Spike/Endurance JMX generation, Non-GUI execution with clean DB/lockout resets, deterministic raw .jtl parsing via scripts/parse_jtl.py, and source-verified optimization review.
---

# Performance Testing & Log Analysis Workflow (`perf-testing-workflow`)

Use this skill whenever you need to design, execute, and analyze JMeter performance tests for a REST backend API (e.g., EShop endpoints or any HTTP JSON service) while avoiding common LLM pitfalls (hardcoded CSV paths, weak assertions, unverified `statistics.json` percentiles, or hallucinated DB optimizations).

## Required Inputs

Before starting, collect or confirm from the user/workspace:
1. **SUT backend path & Base URL** (e.g., `eshop-sut/backend`, `http://localhost:3000`).
2. **Target E2E workflow** covering 3 endpoint groups: **Auth-heavy**, **Read-heavy**, and **Transactional** (e.g., Login → List/Search Products → Add to Cart → Checkout, or Admin CRUD).
3. **Naming metadata:** `StudentID` and `YYYYMMDD` for `{StudentID}_{ScenarioType}_{YYYYMMDD}.jmx`.
4. **JMeter CLI path** (e.g., `jmeter` or `D:\Program Files\apache-jmeter-5.6.3\bin\jmeter.bat`).

---

## Stage 1 — SUT Discovery & E2E Flow Mapping

1. Inspect the backend source code (routes, auth middleware, database setup/seed files) — **never assume endpoints, status codes, or DB engine**.
2. Record:
   - Exact HTTP methods, paths, request/response JSON schemas, and required headers (`Authorization: Bearer <token>`, `Content-Type: application/json; charset=UTF-8`).
   - Database engine & concurrency traits (e.g., SQLite rollback journal vs. WAL, table schema, seed reset behavior).
   - Security/lockout rules (e.g., failed login lockout threshold & SQL/API reset procedure).
3. Map the chosen E2E flow explicitly to:
   - **Auth-heavy** (login + JWT/session verification)
   - **Read-heavy** (`GET` list/detail/search)
   - **Transactional** (`POST`/`PUT`/`DELETE` state-changing DB operations; prefer self-cleaning flows when looping).

---

## Stage 2 — Data-Driven CSV & JMeter Test Plans (`.jmx`)

1. **Create CSV data file** under `data/<workflow>.csv` with sufficient rows and valid seeded credentials to avoid unintended lockouts during normal load.
2. **Generate 3 core scenarios + optional Endurance/Soak:**
   - `{StudentID}_Load_{YYYYMMDD}.jmx` — Listener: **`Summary Report`**
   - `{StudentID}_Stress_{YYYYMMDD}.jmx` — Listener: **`Aggregate Report`**
   - `{StudentID}_Spike_{YYYYMMDD}.jmx` — Listener: **`View Results Tree`** *(Errors Only; executed Non-GUI)*
   - `{StudentID}_Endurance_{YYYYMMDD}.jmx` *(10–15 min sustained load)* — Listener: **`Response Time Graph`**
3. **Mandatory JMX Guardrails (learned from Human Review):**
   - **No duplicate listeners** across Load, Stress, and Spike.
   - **Dynamic CSV path:** use `${__P(csvFile,${__groovy(org.apache.jmeter.services.FileServer.getFileServer().getBaseDir())}/data/<file>.csv)}` so CLI runs work from any working directory.
   - **CLI-overridable load params:** parameterize threads, ramp-up, and duration with `${__P(threads,<default>)}`, `${__P(rampup,<default>)}`, `${__P(duration,<default>)}`.
   - **UTF-8 & clean headers:** set `Content-Type: application/json; charset=UTF-8` on JSON write requests; omit `Authorization` on public endpoints.
   - **Strict assertions:** use `JSONPathAssertion` (avoid fragile Vietnamese/non-ASCII substring matches on Windows JVMs), plus separate `ResponseAssertion` checking `response_code != 403` when login lockout exists.
   - **SLA & functional lockout isolation (Stress):** optionally attach a `DurationAssertion` (e.g., `500 ms`) to surface latency breaking points, and place intentional lockout verification in a separate `tearDown Thread Group` using a secondary account with sampler prefix `TD_` so it never pollutes main-flow metrics.

---

## Stage 3 — Smoke Verification & Non-GUI Execution

1. **Run a quick Smoke Test first** (`-Jthreads=2 -Jrampup=2 -Jduration=15`) and verify `0%` errors across all E2E steps before full runs.
2. **Enforce clean state between scenarios:**
   - Restart the backend (or run DB reset/seed) before each scenario so leftover rows from Stress do not bloat `GET` payloads in subsequent runs.
   - If Stress triggered account lockout, capture DB state (`SELECT`), run the reset (`UPDATE`), and verify clean state before continuing.
3. **Execute Non-GUI CLI** while monitoring backend process CPU/RAM in the same frame:
   ```powershell
   jmeter -n -t <Scenario>.jmx -l results/<Scenario>.jtl -e -o reports/<scenario>_html
   ```

---

## Stage 4 — Deterministic Raw `.jtl` Analysis (Anti-Hallucination)

**Never compute percentiles by hand or copy JMeter's `statistics.json` `Total` row as pooled percentiles.** Always run the bundled parser script directly on the raw `.jtl` files:

```powershell
python agent-skill/perf-testing-workflow/scripts/parse_jtl.py ^
  --jtl results/<Load>.jtl results/<Stress>.jtl results/<Spike>.jtl ^
  --exclude-prefix TD_ ^
  --out-json results/metrics.json ^
  --out-md results/jtl_summary.md
```

Optional regression check against a saved baseline JSON (for Continuous Performance Testing):

```powershell
python agent-skill/perf-testing-workflow/scripts/parse_jtl.py ^
  --jtl results/<Scenario>.jtl ^
  --baseline perf/baselines/<scenario>.json
```

The script automatically computes:
- Exact **nearest-rank** `p50`, `p90`, `p95`, `p99`, `mean`, `max` on all raw samples and per-endpoint.
- Actual wall-clock **throughput (RPS)** from `min(timeStamp)` to `max(timeStamp + elapsed)`.
- **Error decomposition:** separates HTTP `4xx/5xx` errors, `DurationAssertion` SLA violations (`responseCode=200`), and intentional `TD_*` tearDown samples.
- **Connection & payload telemetry:** `Connect` mean/p95/max (to rule out TCP bottleneck) and average/max `bytes` per endpoint (to detect payload bloat).

---

## Stage 5 — Source-Verified Optimization Review & Audit Trail

1. Propose optimizations **only after cross-checking the actual backend code**:
   - Cite exact `file:line` evidence for every **Feasible** optimization (e.g., SQLite `PRAGMA journal_mode = WAL`, missing indexes, unpaginated `SELECT *`, unnecessary `UPDATE` on valid login).
   - Explicitly reject **Hallucinated / out-of-scope** ideas that contradict the measured data or stack (e.g., SQLite connection pooling for single-writer file locks, or caching fast HS256 `jwt.verify` when public `GET` endpoints suffer identical queue latency).
2. Record every interaction (AI tool, date/time, prompt, output) in the project's AI Audit log (`prompt_log.md`) and commit each completed stage cleanly with Conventional Commits.
