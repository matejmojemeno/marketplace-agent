"""Bazos.cz search scraper.

Fetches search results from bazos.cz and parses them into structured
BazosListing objects.  Uses aiohttp for async HTTP and BeautifulSoup for
HTML parsing.  No headless browser required — the site is server-side
rendered.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
from urllib.parse import urlencode

import aiohttp
from bs4 import BeautifulSoup, Tag

from schemes import BazosListing, BazosSearchParams, BazosSearchResult

logger = logging.getLogger(__name__)

BASE_URL = "https://www.bazos.cz"
SEARCH_PATH = "/search.php"
ITEMS_PER_PAGE = 20

# Realistic browser headers to avoid being blocked.
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "cs,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

# Rate limiting: random delay range (seconds) between page fetches.
DELAY_MIN = 2.0
DELAY_MAX = 5.0


class BazosCrawler:
    """Async scraper for bazos.cz search results."""

    def __init__(self, session: aiohttp.ClientSession | None = None) -> None:
        self._external_session = session is not None
        self._session = session

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers=DEFAULT_HEADERS)
        return self._session

    async def close(self) -> None:
        """Close the HTTP session if we created it ourselves."""
        if not self._external_session and self._session and not self._session.closed:
            await self._session.close()

    # -- Public API ----------------------------------------------------------

    async def search(self, params: BazosSearchParams) -> BazosSearchResult:
        """Execute a Bazos search and return parsed results.

        Fetches up to ``params.max_pages`` pages of results, with a random
        delay between each page fetch to be respectful.
        """
        session = await self._get_session()

        all_listings: list[BazosListing] = []
        total_count: int | None = None

        for page in range(params.max_pages):
            offset = page * ITEMS_PER_PAGE
            url = self._build_search_url(params, offset)

            logger.info("Fetching page %d: %s", page + 1, url)

            try:
                html = await self._fetch_page(session, url)
            except Exception:
                logger.exception("Failed to fetch page %d", page + 1)
                break

            listings, page_total = self._parse_search_page(html, params.category)

            if page == 0:
                total_count = page_total

            all_listings.extend(listings)

            # Stop if this page returned fewer items than a full page (last page).
            if len(listings) < ITEMS_PER_PAGE:
                break

            # Rate limit: wait before fetching the next page.
            if page < params.max_pages - 1:
                delay = random.uniform(DELAY_MIN, DELAY_MAX)
                logger.debug("Sleeping %.1fs before next page", delay)
                await asyncio.sleep(delay)

        return BazosSearchResult(
            query=params.query,
            category=params.category,
            total_count=total_count,
            listings=all_listings,
        )

    # -- URL construction ----------------------------------------------------

    @staticmethod
    def _build_search_url(params: BazosSearchParams, offset: int = 0) -> str:
        """Build the full search URL from parameters and page offset."""
        query_params: dict[str, str | int] = {
            "hledat": params.query,
            "rubriky": params.category,
            "hlokalita": params.location,
            "humkreis": params.radius_km,
        }

        if params.price_min is not None:
            query_params["cenaod"] = params.price_min
        else:
            query_params["cenaod"] = ""

        if params.price_max is not None:
            query_params["cenado"] = params.price_max
        else:
            query_params["cenado"] = ""

        if offset > 0:
            query_params["crz"] = offset

        return f"{BASE_URL}{SEARCH_PATH}?{urlencode(query_params)}"

    # -- HTTP ----------------------------------------------------------------

    @staticmethod
    async def _fetch_page(
        session: aiohttp.ClientSession, url: str
    ) -> str:
        """Fetch a single page and return the HTML body as a string."""
        async with session.get(url) as response:
            response.raise_for_status()
            return await response.text()

    # -- HTML parsing --------------------------------------------------------

    @classmethod
    def _parse_search_page(
        cls, html: str, category: str = "www"
    ) -> tuple[list[BazosListing], int | None]:
        """Parse a full search results page.

        Args:
            html: Raw HTML of the search results page.
            category: The category code used for the search, used as
                fallback when listing URLs are relative.

        Returns:
            A tuple of (list of parsed listings, total result count or None).
        """
        soup = BeautifulSoup(html, "html.parser")

        # Extract total count from text like "Zobrazeno 1-20 inzerátů z 1 289"
        total_count = cls._extract_total_count(soup)

        # Each listing is a <div class="inzeraty inzeratyflex">
        listing_divs = soup.find_all("div", class_="inzeraty")
        listings: list[BazosListing] = []

        for div in listing_divs:
            if not isinstance(div, Tag):
                continue
            listing = cls._parse_listing(div, fallback_category=category)
            if listing is not None:
                listings.append(listing)

        return listings, total_count

    @classmethod
    def _extract_total_count(cls, soup: BeautifulSoup) -> int | None:
        """Extract the total number of results from the page header.

        Looks for text like "Zobrazeno 1-20 inzerátů z 1 289".
        """
        header_div = soup.find("div", class_="listainzerat")
        if not header_div:
            return None

        text = header_div.get_text()
        match = re.search(r"z\s+([\d\s]+)", text)
        if match:
            count_str = match.group(1).replace(" ", "").replace("\xa0", "")
            try:
                return int(count_str)
            except ValueError:
                pass

        return None

    @classmethod
    def _parse_listing(
        cls, div: Tag, fallback_category: str = "www"
    ) -> BazosListing | None:
        """Parse a single listing div into a BazosListing.

        Args:
            div: The listing ``<div class="inzeraty">`` element.
            fallback_category: Category code to use when the listing URL
                is relative and the category can't be extracted from it.

        Returns None if the listing cannot be parsed (e.g. malformed HTML).
        """
        # -- Title and URL ---------------------------------------------------
        nadpis_div = div.find("div", class_="inzeratynadpis")
        if not nadpis_div:
            return None

        title_link = nadpis_div.find("h2", class_="nadpis")
        if not title_link:
            return None

        a_tag = title_link.find("a")
        if not a_tag:
            return None

        title = a_tag.get_text(strip=True)
        url = a_tag.get("href", "")

        # Resolve relative URLs to absolute.
        if url.startswith("/"):
            # When searching within a category, URLs are relative.
            # Use the category subdomain to build the full URL.
            cat = fallback_category if fallback_category != "www" else "www"
            url = f"https://{cat}.bazos.cz{url}"

        # -- Category from URL subdomain -------------------------------------
        category = cls._extract_category_from_url(url)

        # -- Image -----------------------------------------------------------
        img_tag = nadpis_div.find("img", class_="obrazek")
        image_url = img_tag.get("src") if img_tag else None

        # -- Date ------------------------------------------------------------
        date = None
        date_span = nadpis_div.find("span", class_="velikost10")
        if date_span:
            date_text = date_span.get_text()
            date_match = re.search(r"\[(.+?)\]", date_text)
            if date_match:
                date = date_match.group(1).strip()

        # -- Description -----------------------------------------------------
        popis_div = div.find("div", class_="popis")
        description = popis_div.get_text(strip=True) if popis_div else ""

        # -- Price -----------------------------------------------------------
        price_div = div.find("div", class_="inzeratycena")
        price_raw = ""
        price: int | None = None
        if price_div:
            price_span = price_div.find("span", attrs={"translate": "no"})
            if price_span:
                price_raw = price_span.get_text(strip=True)
            else:
                price_raw = price_div.get_text(strip=True)
            price = cls._parse_price(price_raw)

        # -- Location --------------------------------------------------------
        lok_div = div.find("div", class_="inzeratylok")
        location = ""
        postal_code = None
        if lok_div:
            parts = lok_div.get_text(separator="\n").strip().split("\n")
            parts = [p.strip() for p in parts if p.strip()]
            if parts:
                location = parts[0]
            if len(parts) > 1:
                postal_code = parts[-1]

        # -- Views -----------------------------------------------------------
        views_div = div.find("div", class_="inzeratyview")
        views: int | None = None
        if views_div:
            views_text = views_div.get_text(strip=True)
            views_match = re.search(r"(\d+)", views_text)
            if views_match:
                views = int(views_match.group(1))

        return BazosListing(
            title=title,
            url=url,
            price=price,
            price_raw=price_raw,
            location=location,
            postal_code=postal_code,
            description=description,
            image_url=image_url,
            views=views,
            date=date,
            category=category,
        )

    @staticmethod
    def _parse_price(price_text: str) -> int | None:
        """Parse a numeric price from Bazos price text.

        Handles formats like:
        - "13 000 Kč"  → 13000
        - "1 Kč"       → 1
        - "Dohodou"    → None
        - "V textu"    → None
        - "Zdarma"     → None (price is 0 semantically, but we store None
          to distinguish from actual zero-priced items)

        Returns None if the price cannot be parsed as a number.
        """
        # Strip everything except digits and spaces, then try to parse.
        cleaned = price_text.replace("Kč", "").replace("\xa0", " ").strip()
        cleaned = re.sub(r"\s+", "", cleaned)

        if not cleaned:
            return None

        try:
            return int(cleaned)
        except ValueError:
            return None

    @staticmethod
    def _extract_category_from_url(url: str) -> str | None:
        """Extract the category from a listing URL subdomain.

        For example:
        - "https://nabytek.bazos.cz/inzerat/123/..." → "nabytek"
        - "https://www.bazos.cz/inzerat/123/..." → None
        """
        match = re.match(r"https?://(\w+)\.bazos\.cz/", url)
        if match:
            subdomain = match.group(1)
            if subdomain not in ("www",):
                return subdomain
        return None
