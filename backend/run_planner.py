#!/usr/bin/env python3
"""CLI script to test the query planner.

Usage:
    python run_planner.py "šedá pohovka do malého bytu pod 8000"
    python run_planner.py "iPhone 13 128gb"
    python run_planner.py "lightweight gravel bike near Brno under 25000"
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from llm_client import OllamaClient
from planner import QueryPlanner, PlannerError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the query planner on a natural language search query.",
    )
    parser.add_argument("query", help="Natural language search query")
    parser.add_argument(
        "--model",
        default="qwen2.5:7b",
        help="Ollama model name (default: qwen2.5:7b)",
    )
    parser.add_argument(
        "--ollama-url",
        default="http://localhost:11434",
        help="Ollama base URL (default: http://localhost:11434)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging",
    )
    return parser


async def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    client = OllamaClient(model=args.model, base_url=args.ollama_url)

    # Check Ollama availability.
    available = await client.is_available()
    if not available:
        print(
            f"ERROR: Ollama is not available at {args.ollama_url} "
            f"or model '{args.model}' is not pulled.\n\n"
            f"Start Ollama with:  ollama serve\n"
            f"Pull the model with:  ollama pull {args.model}",
            file=sys.stderr,
        )
        sys.exit(1)

    planner = QueryPlanner(client=client)

    print(f"\nQuery: {args.query}", file=sys.stderr)
    print(f"Model: {args.model}", file=sys.stderr)
    print("Planning...\n", file=sys.stderr)

    try:
        result = await planner.plan(args.query)
    except PlannerError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    # Pretty-print to stderr.
    print(f"Category: {result.category or 'N/A'}", file=sys.stderr)
    print(f"Retrieval queries ({len(result.retrieval_queries)}):", file=sys.stderr)
    for i, q in enumerate(result.retrieval_queries, 1):
        print(f"  {i}. {q}", file=sys.stderr)

    if result.constraints.price_min or result.constraints.price_max:
        price_parts = []
        if result.constraints.price_min:
            price_parts.append(f"min {result.constraints.price_min} Kč")
        if result.constraints.price_max:
            price_parts.append(f"max {result.constraints.price_max} Kč")
        print(f"Price: {', '.join(price_parts)}", file=sys.stderr)

    if result.constraints.location:
        loc = result.constraints.location
        if result.constraints.radius_km:
            loc += f" (+{result.constraints.radius_km} km)"
        print(f"Location: {loc}", file=sys.stderr)

    if result.semantic_attributes:
        print(
            f"Semantic attributes: {', '.join(result.semantic_attributes)}",
            file=sys.stderr,
        )

    # Structured JSON to stdout.
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
