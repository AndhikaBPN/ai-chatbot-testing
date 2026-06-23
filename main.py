#!/usr/bin/env python3
"""Entry point for the AI chatbot testing framework."""

import argparse
import sys
from src.runner import run


def main():
    parser = argparse.ArgumentParser(description="AI Chatbot Testing Framework")
    parser.add_argument("--run-id", default="run-01", help="Identifier for this test run")
    parser.add_argument("--adapter", choices=["ppob", "rest", "whatsapp", "websocket"], help="Target adapter")
    parser.add_argument("--seed-filter", help="Filter seeds by ID prefix (e.g. 'pulsa', 'attack')")
    parser.add_argument("--persona", help="Run only this persona (e.g. 'normal', 'attacker')")
    args = parser.parse_args()

    report = run(
        run_id=args.run_id,
        adapter_name=args.adapter,
        seed_filter=args.seed_filter,
        persona_filter=args.persona,
    )
    if report is None:
        sys.exit(1)


if __name__ == "__main__":
    main()
