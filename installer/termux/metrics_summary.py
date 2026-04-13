#!/usr/bin/env python3
"""
Summarize ClawMobile tool-audit metrics for assignment reporting.

Usage examples:
  python3 installer/termux/metrics_summary.py
  python3 installer/termux/metrics_summary.py --tool android_ui_dump
  python3 installer/termux/metrics_summary.py --file /root/.openclaw/workspace/logs/tool-audit.jsonl
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any


DEFAULT_AUDIT_FILE = Path("/root/.openclaw/workspace/logs/tool-audit.jsonl")


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int((q / 100.0) * (len(ordered) - 1)))
    return float(ordered[idx])


def parse_lines(path: Path) -> list[dict[str, Any]]:
    lines = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            line = json.loads(raw)
            if isinstance(line, dict):
                lines.append(line)
        except json.JSONDecodeError:
            # Skip malformed line to keep report generation resilient.
            continue
    return lines


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    ok_rows = [r for r in rows if r.get("ok") is True]
    latency = [
        float(r["elapsed_ms"])
        for r in rows
        if isinstance(r.get("elapsed_ms"), (int, float))
    ]
    summary: dict[str, Any] = {
        "samples": total,
        "ok_samples": len(ok_rows),
        "success_rate_pct": (len(ok_rows) / total * 100.0) if total else 0.0,
    }

    if latency:
        summary.update(
            {
                "avg_ms": statistics.fmean(latency),
                "min_ms": min(latency),
                "p50_ms": percentile(latency, 50),
                "p95_ms": percentile(latency, 95),
                "max_ms": max(latency),
            }
        )

    raw_sizes = [
        int(r["raw_xml_bytes"])
        for r in rows
        if isinstance(r.get("raw_xml_bytes"), (int, float))
    ]
    filtered_sizes = [
        int(r["filtered_xml_bytes"])
        for r in rows
        if isinstance(r.get("filtered_xml_bytes"), (int, float))
    ]
    if raw_sizes and filtered_sizes and len(raw_sizes) == len(filtered_sizes):
        raw_avg = statistics.fmean(raw_sizes)
        filtered_avg = statistics.fmean(filtered_sizes)
        reduction = ((raw_avg - filtered_avg) / raw_avg * 100.0) if raw_avg else 0.0
        summary.update(
            {
                "raw_xml_avg_bytes": raw_avg,
                "filtered_xml_avg_bytes": filtered_avg,
                "xml_reduction_pct": reduction,
            }
        )

    return summary


def print_section(title: str, data: dict[str, Any]) -> None:
    print(f"\n== {title} ==")
    if not data.get("samples"):
        print("No matching samples.")
        return

    print(f"samples: {data['samples']}")
    print(f"success_rate: {data['success_rate_pct']:.1f}%")
    if "avg_ms" in data:
        print(
            "latency_ms: "
            f"avg={data['avg_ms']:.1f}, "
            f"min={data['min_ms']:.1f}, "
            f"p50={data['p50_ms']:.1f}, "
            f"p95={data['p95_ms']:.1f}, "
            f"max={data['max_ms']:.1f}"
        )
    if "xml_reduction_pct" in data:
        print(
            "xml_bytes: "
            f"raw_avg={data['raw_xml_avg_bytes']:.0f}, "
            f"filtered_avg={data['filtered_xml_avg_bytes']:.0f}, "
            f"reduction={data['xml_reduction_pct']:.1f}%"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize ClawMobile tool audit metrics.")
    parser.add_argument(
        "--file",
        default=str(DEFAULT_AUDIT_FILE),
        help="Path to tool-audit.jsonl (default: /root/.openclaw/workspace/logs/tool-audit.jsonl)",
    )
    parser.add_argument(
        "--tool",
        default="android_ui_dump",
        help="Primary tool to summarize (default: android_ui_dump)",
    )
    parser.add_argument(
        "--include-all-tools",
        action="store_true",
        help="Also print per-tool summary for all tools in the audit file.",
    )
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"Audit file not found: {path}")
        return 1

    rows = [r for r in parse_lines(path) if r.get("phase") == "end"]
    focus = [r for r in rows if r.get("tool") == args.tool]
    print_section(f"Summary ({args.tool})", summarize(focus))

    if args.include_all_tools:
        tools = sorted({str(r.get("tool")) for r in rows if r.get("tool")})
        for tool in tools:
            print_section(f"Summary ({tool})", summarize([r for r in rows if r.get("tool") == tool]))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
