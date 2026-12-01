#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reusable raw JMeter .jtl log parser for the perf-testing-workflow Agent Skill.

Features:
  - Computes exact nearest-rank percentiles (p50, p90, p95, p99) directly from raw .jtl
  - Separates main E2E flow from tearDown functional samples (default prefix: TD_)
  - Decomposes HTTP errors vs. SLA DurationAssertion failures (responseCode=200)
  - Reports per-label latency/errors/bytes and TCP Connect telemetry
  - Outputs human-readable console summary, Markdown table (--out-md), and JSON (--out-json)
  - Optional baseline p95 regression check (--baseline <baseline.json>)

Usage:
  python parse_jtl.py --jtl results/load.jtl results/stress.jtl --out-json results/metrics.json --out-md results/summary.md
"""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def nearest_rank(values, q):
    if not values:
        return 0
    ordered = sorted(values)
    idx = int((len(ordered) - 1) * q + 0.5)
    return ordered[idx]


def avg(values):
    return sum(values) / len(values) if values else 0.0


def is_error(row):
    return row.get("success", "").strip().lower() != "true"


def load_jtl(path):
    rows = []
    with Path(path).open(newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            row["_ts"] = int(row["timeStamp"])
            row["_elapsed"] = int(row["elapsed"])
            row["_bytes"] = int(row.get("bytes", 0) or 0)
            row["_connect"] = int(row.get("Connect", 0) or 0)
            row["_threads"] = int(row.get("allThreads", 0) or 0)
            rows.append(row)
    return rows


def summarize_rows(rows):
    if not rows:
        return {
            "samples": 0, "duration_s": 0.0, "throughput_rps": 0.0,
            "mean_ms": 0.0, "p50_ms": 0, "p90_ms": 0, "p95_ms": 0, "p99_ms": 0, "max_ms": 0,
            "errors_total": 0, "error_pct": 0.0,
            "sla_violations": 0, "http_errors": 0, "error_codes": {},
            "connect_mean_ms": 0.0, "connect_p95_ms": 0, "connect_max_ms": 0,
        }

    elapsed = [r["_elapsed"] for r in rows]
    connect = [r["_connect"] for r in rows]
    start = min(r["_ts"] for r in rows)
    end = max(r["_ts"] + r["_elapsed"] for r in rows)
    duration_s = max((end - start) / 1000.0, 0.001)

    err_rows = [r for r in rows if is_error(r)]
    codes = Counter(r.get("responseCode", "") for r in err_rows)
    sla_violations = sum(1 for r in err_rows if r.get("responseCode", "") == "200")
    http_errors = len(err_rows) - sla_violations

    return {
        "samples": len(rows),
        "duration_s": round(duration_s, 3),
        "throughput_rps": round(len(rows) / duration_s, 2),
        "mean_ms": round(avg(elapsed), 2),
        "p50_ms": nearest_rank(elapsed, 0.50),
        "p90_ms": nearest_rank(elapsed, 0.90),
        "p95_ms": nearest_rank(elapsed, 0.95),
        "p99_ms": nearest_rank(elapsed, 0.99),
        "max_ms": max(elapsed),
        "errors_total": len(err_rows),
        "error_pct": round(len(err_rows) / len(rows) * 100.0, 2),
        "sla_violations": sla_violations,
        "http_errors": http_errors,
        "error_codes": dict(codes),
        "connect_mean_ms": round(avg(connect), 4),
        "connect_p95_ms": nearest_rank(connect, 0.95),
        "connect_max_ms": max(connect),
    }


def analyze_file(jtl_path, exclude_prefix):
    rows = load_jtl(jtl_path)
    all_summary = summarize_rows(rows)

    if exclude_prefix:
        main_rows = [r for r in rows if not r["label"].startswith(exclude_prefix)]
        excluded_rows = [r for r in rows if r["label"].startswith(exclude_prefix)]
    else:
        main_rows = rows
        excluded_rows = []

    main_summary = summarize_rows(main_rows)

    by_label = defaultdict(list)
    for r in rows:
        by_label[r["label"]].append(r)

    per_label = {}
    for label in sorted(by_label):
        grp = by_label[label]
        el = [r["_elapsed"] for r in grp]
        bt = [r["_bytes"] for r in grp]
        errs = sum(1 for r in grp if is_error(r))
        per_label[label] = {
            "samples": len(grp),
            "mean_ms": round(avg(el), 2),
            "p95_ms": nearest_rank(el, 0.95),
            "max_ms": max(el),
            "errors": errs,
            "error_pct": round(errs / len(grp) * 100.0, 2),
            "avg_bytes": round(avg(bt)),
            "max_bytes": max(bt),
        }

    return {
        "file": str(Path(jtl_path).name),
        "all_samples": all_summary,
        "main_flow": main_summary,
        "excluded_samples": len(excluded_rows),
        "per_label": per_label,
    }


def evaluate_baseline(current_metrics, baseline_path):
    base = json.loads(Path(baseline_path).read_text(encoding="utf-8"))
    base_p95 = float(base["p95"])
    cur_p95 = float(current_metrics["main_flow"]["p95_ms"])
    delta_pct = ((cur_p95 - base_p95) / base_p95 * 100.0) if base_p95 else 0.0
    warn_limit = max(base_p95 * 1.10, base_p95 + 3.0)
    fail_limit = max(base_p95 * 1.15, base_p95 + 5.0)
    if cur_p95 > fail_limit:
        verdict = "FAIL"
    elif cur_p95 > warn_limit:
        verdict = "WARN"
    else:
        verdict = "PASS"
    return {
        "baseline_p95_ms": base_p95,
        "current_p95_ms": cur_p95,
        "delta_pct": round(delta_pct, 2),
        "warn_limit_ms": round(warn_limit, 2),
        "fail_limit_ms": round(fail_limit, 2),
        "verdict": verdict,
    }


def render_markdown(results):
    lines = [
        "# Raw JTL Performance Summary",
        "",
        "| File | Main Samples | RPS | Mean (ms) | p50 | p90 | p95 | p99 | Max | HTTP Err | SLA Err | Connect p95/Max |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for item in results:
        m = item["main_flow"]
        lines.append(
            f"| `{item['file']}` | {m['samples']:,} | {m['throughput_rps']:.2f} | "
            f"{m['mean_ms']:.2f} | {m['p50_ms']} | {m['p90_ms']} | {m['p95_ms']} | "
            f"{m['p99_ms']} | {m['max_ms']} | {m['http_errors']} | "
            f"{m['sla_violations']} ({m['error_pct']:.2f}%) | {m['connect_p95_ms']}/{m['connect_max_ms']} ms |"
        )
    lines.append("")
    for item in results:
        lines.append(f"## Per-Endpoint: `{item['file']}`")
        lines.append("")
        lines.append("| Endpoint | Samples | Mean (ms) | p95 (ms) | Max (ms) | Errors (%) | Avg Bytes |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: |")
        for lbl, st in item["per_label"].items():
            lines.append(
                f"| `{lbl}` | {st['samples']:,} | {st['mean_ms']:.2f} | {st['p95_ms']} | "
                f"{st['max_ms']} | {st['errors']} ({st['error_pct']:.2f}%) | {st['avg_bytes']:,} |"
            )
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Parse raw JMeter .jtl files with exact nearest-rank percentiles.")
    parser.add_argument("--jtl", nargs="+", required=True, help="One or more raw .jtl file paths")
    parser.add_argument("--exclude-prefix", default="TD_", help="Sampler label prefix excluded from main_flow metrics (default: TD_)")
    parser.add_argument("--out-json", help="Optional output path for structured metrics.json")
    parser.add_argument("--out-md", help="Optional output path for Markdown summary table")
    parser.add_argument("--baseline", help="Optional baseline JSON file (with 'p95' key) to evaluate PASS/WARN/FAIL on the first --jtl")
    args = parser.parse_args()

    results = [analyze_file(p, args.exclude_prefix) for p in args.jtl]
    payload = {"runs": results}

    if args.baseline and results:
        payload["regression_check"] = evaluate_baseline(results[0], args.baseline)

    if args.out_json:
        out_p = Path(args.out_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    md = render_markdown(results)
    if args.out_md:
        out_m = Path(args.out_md)
        out_m.parent.mkdir(parents=True, exist_ok=True)
        out_m.write_text(md, encoding="utf-8")

    for item in results:
        m = item["main_flow"]
        print(
            f"[{item['file']}] main_n={m['samples']} (excluded={item['excluded_samples']}) "
            f"rps={m['throughput_rps']} mean={m['mean_ms']}ms p50={m['p50_ms']}ms "
            f"p90={m['p90_ms']}ms p95={m['p95_ms']}ms p99={m['p99_ms']}ms max={m['max_ms']}ms "
            f"http_err={m['http_errors']} sla_err={m['sla_violations']} ({m['error_pct']}%)"
        )
    if "regression_check" in payload:
        rc = payload["regression_check"]
        print(
            f"[BASELINE CHECK] verdict={rc['verdict']} base_p95={rc['baseline_p95_ms']}ms "
            f"cur_p95={rc['current_p95_ms']}ms delta={rc['delta_pct']}%"
        )
        if rc["verdict"] == "FAIL":
            sys.exit(2)


if __name__ == "__main__":
    main()
