#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Task 2 evidence: recompute the metrics cited in Report.md directly from the
raw JMeter .jtl files (no statistics.json, no HTML report).

Usage:
    python analyze_jtl.py

Output:
    results/jtl_analysis.txt
"""

import csv
import math
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
RESULT_DIR = BASE / "results"
OUT_FILE = RESULT_DIR / "jtl_analysis.txt"

FILES = [
    ("Load", "23120226_Load_20261130.jtl"),
    ("Stress", "23120226_Stress_20261130.jtl"),
    ("Spike", "23120226_Spike_20261130.jtl"),
    ("Endurance", "23120226_Endurance_20261130.jtl"),
]

TX_LABELS = (
    "03_POST_Create_Category",
    "04_PUT_Update_Category",
    "05_DELETE_Category",
)


def read_rows(filename):
    with (RESULT_DIR / filename).open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        row["_ts"] = int(row["timeStamp"])
        row["_elapsed"] = int(row["elapsed"])
        row["_bytes"] = int(row["bytes"])
        row["_connect"] = int(row["Connect"])
        row["_threads"] = int(row["allThreads"])
    return rows


def percentile(values, q):
    """Nearest-rank percentile with index = round((n - 1) * q)."""
    ordered = sorted(values)
    index = int((len(ordered) - 1) * q + 0.5)
    return index, ordered[index]


def mean(values):
    return sum(values) / len(values) if values else 0.0


def is_error(row):
    return row["success"].strip().lower() != "true"


def scenario_summary(rows):
    elapsed = [r["_elapsed"] for r in rows]
    start = min(r["_ts"] for r in rows)
    end = max(r["_ts"] + r["_elapsed"] for r in rows)
    duration = (end - start) / 1000.0
    errors = [r for r in rows if is_error(r)]
    return {
        "n": len(rows),
        "start": start,
        "end": end,
        "duration": duration,
        "rps": len(rows) / duration if duration else 0.0,
        "mean": mean(elapsed),
        "p50": percentile(elapsed, 0.50)[1],
        "p90": percentile(elapsed, 0.90)[1],
        "p95": percentile(elapsed, 0.95)[1],
        "p99": percentile(elapsed, 0.99)[1],
        "max": max(elapsed),
        "errors": len(errors),
    }


def write_overall(lines, name, rows):
    s = scenario_summary(rows)
    lines.append(f"[{name}]")
    lines.append(f"  samples={s['n']} duration={s['duration']:.3f}s "
                 f"throughput={s['rps']:.2f} req/s")
    lines.append(f"  mean={s['mean']:.2f}ms p50={s['p50']}ms p90={s['p90']}ms "
                 f"p95={s['p95']}ms p99={s['p99']}ms max={s['max']}ms")
    lines.append(f"  errors={s['errors']} ({s['errors'] / s['n'] * 100:.2f}%)")
    codes = Counter(r["responseCode"] for r in rows if is_error(r))
    lines.append(f"  error response codes: {dict(codes)}")
    lines.append("")


def write_per_label(lines, name, rows):
    lines.append(f"[{name}] per-label")
    for label in sorted(set(r["label"] for r in rows)):
        subset = [r for r in rows if r["label"] == label]
        elapsed = [r["_elapsed"] for r in subset]
        errors = sum(1 for r in subset if is_error(r))
        lines.append(
            f"  {label:<32} n={len(subset):<6} mean={mean(elapsed):8.2f} "
            f"p95={percentile(elapsed, 0.95)[1]:>5} max={max(elapsed):>5} "
            f"err={errors} ({errors / len(subset) * 100:.2f}%) "
            f"avgBytes={mean([r['_bytes'] for r in subset]):.0f}"
        )
    lines.append("")


def write_stress_details(lines, rows):
    start = min(r["_ts"] for r in rows)
    n = len(rows)
    elapsed = [r["_elapsed"] for r in rows]

    sla_fail = [r for r in rows if is_error(r) and r["responseCode"] == "200"]
    locked = [r for r in rows if r["responseCode"] == "403"]
    main_flow = [r for r in rows if not r["label"].startswith("TD_")]

    lines.append("[Stress] error-rate decomposition")
    lines.append(f"  total samples                : {n}")
    lines.append(f"  DurationAssertion failures   : {len(sla_fail)} (responseCode 200)")
    lines.append(f"  intentional HTTP 403 (TD_03) : {len(locked)}")
    lines.append(f"  main E2E samples             : {len(main_flow)}")
    lines.append(f"  main E2E error rate          : {len(sla_fail)}/{len(main_flow)} "
                 f"= {len(sla_fail) / len(main_flow) * 100:.4f}%")
    lines.append(f"  aggregated rate incl. TD_03  : {len(sla_fail) + len(locked)}/{n} "
                 f"= {(len(sla_fail) + len(locked)) / n * 100:.4f}%")
    lines.append("")

    connects = [r["_connect"] for r in rows]
    lines.append("[Stress] connection setup (Connect column)")
    lines.append(f"  mean={mean(connects):.4f}ms max={max(connects)}ms "
                 f"p95={percentile(connects, 0.95)[1]}ms")
    lines.append("")

    first_fail = min(sla_fail, key=lambda r: r["_ts"])
    lines.append("[Stress] first SLA violation (>500 ms)")
    lines.append(f"  at +{(first_fail['_ts'] - start) / 1000:.2f}s "
                 f"label={first_fail['label']} elapsed={first_fail['_elapsed']}ms "
                 f"allThreads={first_fail['_threads']}")
    lines.append("")

    lines.append("[Stress] fixed 30 s windows")
    lines.append("  window        n     rps   mean    p95    max  maxVU  avgGetBytes")
    for w in range(0, 240, 30):
        subset = [r for r in rows if w * 1000 <= r["_ts"] - start < (w + 30) * 1000]
        if not subset:
            continue
        el = [r["_elapsed"] for r in subset]
        get_rows = [r["_bytes"] for r in subset if r["label"] == "02_GET_Categories"]
        lines.append(
            f"  [{w:>3}-{w + 30:>3}s] {len(subset):>5} {len(subset) / 30:>7.2f} "
            f"{mean(el):>7.1f} {percentile(el, 0.95)[1]:>7} {max(el):>6} "
            f"{max(r['_threads'] for r in subset):>6} "
            f"{mean(get_rows) if get_rows else 0:>12.0f}"
        )
    lines.append("")

    lines.append("[Stress] p95 by concurrent threads (allThreads bucket)")
    lines.append("  bucket      all_n  all_p95  tx_n  tx_p95")
    all_buckets = defaultdict(list)
    tx_buckets = defaultdict(list)
    for r in rows:
        bucket = r["_threads"] // 10 * 10
        all_buckets[bucket].append(r["_elapsed"])
        if r["label"] in TX_LABELS:
            tx_buckets[bucket].append(r["_elapsed"])
    for bucket in sorted(all_buckets):
        all_vals = all_buckets[bucket]
        tx_vals = tx_buckets.get(bucket, [])
        lines.append(
            f"  {bucket:>3}-{bucket + 9:<3} {len(all_vals):>6} "
            f"{percentile(all_vals, 0.95)[1]:>8} {len(tx_vals):>5} "
            f"{(percentile(tx_vals, 0.95)[1] if tx_vals else 0):>7}"
        )
    lines.append("")

    labels = Counter(r["label"] for r in rows)
    lines.append("[Stress] write-path counts")
    lines.append(f"  POST={labels['03_POST_Create_Category']} "
                 f"PUT={labels['04_PUT_Update_Category']} "
                 f"DELETE={labels['05_DELETE_Category']} "
                 f"(POST-DELETE={labels['03_POST_Create_Category'] - labels['05_DELETE_Category']})")
    lines.append("")

    lines.append("[Stress] cited percentile indexes (nearest-rank, n=%d)" % n)
    for q in (0.50, 0.90, 0.95, 0.99):
        idx, value = percentile(elapsed, q)
        lines.append(f"  q={q:.2f} index={idx} value={value}ms")
    lines.append("")


def main():
    data = {}
    for name, filename in FILES:
        data[name] = read_rows(filename)

    lines = []
    lines.append("=" * 78)
    lines.append("HW05 - TASK 2 RAW .JTL VERIFICATION")
    lines.append("Generated by analyze_jtl.py (nearest-rank percentile)")
    lines.append("No statistics.json / HTML report is used.")
    lines.append("=" * 78)
    lines.append("")

    for name, _ in FILES:
        write_overall(lines, name, data[name])

    lines.append("=" * 78)
    lines.append("PER-LABEL BREAKDOWN")
    lines.append("=" * 78)
    for name, _ in FILES:
        write_per_label(lines, name, data[name])

    lines.append("=" * 78)
    lines.append("STRESS - DETAILED EVIDENCE")
    lines.append("=" * 78)
    write_stress_details(lines, data["Stress"])

    lines.append("[Spike] per-label queue delay")
    for label in sorted(set(r["label"] for r in data["Spike"])):
        subset = [r for r in data["Spike"] if r["label"] == label]
        lines.append(f"  {label:<32} mean={mean([r['_elapsed'] for r in subset]):.2f}ms")
    lines.append("")

    get_bytes = [r["_bytes"] for r in data["Endurance"] if r["label"] == "02_GET_Categories"]
    lines.append("[Endurance] GET /api/categories payload bytes")
    lines.append(f"  min={min(get_bytes)} avg={mean(get_bytes):.0f} max={max(get_bytes)}")
    lines.append("")

    lines.append("=" * 78)
    lines.append("KEY VALUES CITED IN Report.md")
    lines.append("=" * 78)
    st = scenario_summary(data["Stress"])
    lines.append(f"Stress n={st['n']} p50={st['p50']} p90={st['p90']} "
                 f"p95={st['p95']} p99={st['p99']} max={st['max']}")
    lines.append("Stress Connect mean=%.4f max=%d" % (
        mean([r["_connect"] for r in data["Stress"]]),
        max(r["_connect"] for r in data["Stress"]),
    ))
    st_rows = data["Stress"]
    st_sla = [r for r in st_rows if is_error(r) and r["responseCode"] == "200"]
    st_403 = [r for r in st_rows if r["responseCode"] == "403"]
    st_main = [r for r in st_rows if not r["label"].startswith("TD_")]
    lines.append(
        "Stress main-flow error rate=%.4f%% (%d/%d); intentional 403=%d"
        % (len(st_sla) / len(st_main) * 100, len(st_sla), len(st_main), len(st_403))
    )

    spike_means = {
        label: mean([r["_elapsed"] for r in data["Spike"] if r["label"] == label])
        for label in sorted(set(r["label"] for r in data["Spike"]))
    }
    lines.append(
        "Spike per-label mean range=%.2f-%.2fms; GET mean=%.2fms"
        % (min(spike_means.values()), max(spike_means.values()),
           spike_means.get("02_GET_Categories", 0.0))
    )

    st_start = min(r["_ts"] for r in st_rows)
    get_rows = [r for r in st_rows if r["label"] == "02_GET_Categories"]
    win_first = [r["_bytes"] for r in get_rows if r["_ts"] - st_start < 30_000]
    win_last = [r["_bytes"] for r in get_rows if 210_000 <= r["_ts"] - st_start < 240_000]
    lines.append(
        "Stress GET avg bytes: [0-30s]=%.0f, [210-240s]=%.0f, max=%d"
        % (mean(win_first), mean(win_last), max(r["_bytes"] for r in get_rows))
    )
    lines.append("")

    text = "\n".join(lines)
    OUT_FILE.write_text(text, encoding="utf-8")
    print(f"Wrote {OUT_FILE}")


if __name__ == "__main__":
    main()

