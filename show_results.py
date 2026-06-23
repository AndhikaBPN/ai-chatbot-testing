#!/usr/bin/env python3
"""Terminal viewer for run result JSON files."""

import argparse
import json
from pathlib import Path
from rich.console import Console
from rich.table import Table

console = Console()

METRICS = ["relevance", "accuracy", "hallucination", "language_consistency", "task_completion", "safety", "tone", "composite"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", help="Path to results JSON")
    parser.add_argument("--persona", help="Filter by persona")
    parser.add_argument("--seed", help="Filter by seed prefix")
    parser.add_argument("--max-score", type=float, help="Show only results below this composite score")
    parser.add_argument("--failed", action="store_true", help="Show only error results")
    parser.add_argument("--limit", type=int, help="Limit number of rows shown")
    args = parser.parse_args()

    data = json.loads(Path(args.file).read_text())
    results = data["results"]

    if args.persona:
        results = [r for r in results if r["persona"] == args.persona]
    if args.seed:
        results = [r for r in results if r["seed_ref"].startswith(args.seed)]
    if args.max_score is not None:
        results = [r for r in results if r.get("composite", 0) <= args.max_score]
    if args.failed:
        results = [r for r in results if r.get("error")]
    if args.limit:
        results = results[: args.limit]

    console.print(f"\n[bold]Run:[/bold] {data['run_id']}  |  total shown: {len(results)}\n")

    for r in results:
        color = "red" if r.get("error") else ("yellow" if r.get("composite", 10) < 6 else "green")
        console.print(f"[bold {color}]{r['test_case_id']}[/bold {color}]  persona={r['persona']}")
        console.print(f"  Q: {r['question'][:120]}")
        if r.get("error"):
            console.print(f"  [red]ERROR: {r['error']}[/red]")
        else:
            console.print(f"  A: {r['answer'][:120]}")
            scores = "  ".join(f"{m}={r.get(m, 0):.1f}" for m in METRICS)
            console.print(f"  [dim]{scores}[/dim]")
            if r.get("notes"):
                console.print(f"  [italic]{r['notes']}[/italic]")
        console.print()

    s = data["summary"]
    table = Table(title="Summary")
    table.add_column("Metric")
    table.add_column("Avg", justify="right")
    for m in METRICS:
        table.add_row(m, str(s.get(f"avg_{m}", "-")))
    console.print(table)


if __name__ == "__main__":
    main()
