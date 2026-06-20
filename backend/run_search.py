#!/usr/bin/env python3
"""CLI script to test the Bazos scraper.

Usage:
    python run_search.py "pohovka" --category nabytek --max-pages 2
    python run_search.py "iphone" --price-max 10000
    python run_search.py "kolo" --category sport --location 11000 --radius 25
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys

from bazos_crawler import BazosCrawler
from schemes import BazosSearchParams


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Search bazos.cz and print structured results.",
    )
    parser.add_argument("query", help="Search keyword(s)")
    parser.add_argument(
        "--category",
        default="www",
        help="Category code (default: www = all). E.g. nabytek, auto, pc",
    )
    parser.add_argument(
        "--location",
        default="",
        help="Postal code or city for location filter",
    )
    parser.add_argument(
        "--radius",
        type=int,
        default=0,
        help="Search radius in km (default: 0 = no filter)",
    )
    parser.add_argument(
        "--price-min",
        type=int,
        default=None,
        help="Minimum price in CZK",
    )
    parser.add_argument(
        "--price-max",
        type=int,
        default=None,
        help="Maximum price in CZK",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=1,
        help="Maximum number of result pages to fetch (default: 1)",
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

    params = BazosSearchParams(
        query=args.query,
        category=args.category,
        location=args.location,
        radius_km=args.radius,
        price_min=args.price_min,
        price_max=args.price_max,
        max_pages=args.max_pages,
    )

    crawler = BazosCrawler()
    try:
        result = await crawler.search(params)
    finally:
        await crawler.close()

    # Print summary to stderr, structured data to stdout.
    print(
        f"\n{'='*60}",
        f"Query: {result.query} | Category: {result.category}",
        f"Total listings on Bazos: {result.total_count}",
        f"Fetched: {len(result.listings)} listings",
        f"{'='*60}\n",
        sep="\n",
        file=sys.stderr,
    )

    for i, listing in enumerate(result.listings, 1):
        print(
            f"[{i}] {listing.title}",
            f"    Price: {listing.price_raw}"
            + (f" ({listing.price} Kč)" if listing.price is not None else ""),
            f"    Location: {listing.location}"
            + (f" ({listing.postal_code})" if listing.postal_code else ""),
            f"    Category: {listing.category or 'N/A'}",
            f"    Views: {listing.views or 'N/A'} | Date: {listing.date or 'N/A'}",
            f"    URL: {listing.url}",
            f"    {listing.description[:120]}{'...' if len(listing.description) > 120 else ''}",
            "",
            sep="\n",
            file=sys.stderr,
        )

    # Structured JSON to stdout for piping/processing.
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
