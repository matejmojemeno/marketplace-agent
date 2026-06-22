"""Pydantic schemas for the marketplace agent."""

from __future__ import annotations

from pydantic import BaseModel, Field


class BazosListing(BaseModel):
    """A single listing parsed from a Bazos search results page."""

    title: str
    url: str
    price: int | None = Field(
        default=None,
        description="Parsed numeric price in CZK. None for non-numeric prices (e.g. 'Dohodou').",
    )
    price_raw: str = Field(
        description="Original price text exactly as displayed (e.g. '13 000 Kč', 'Dohodou').",
    )
    location: str = Field(
        description="City or district name (e.g. 'Praha 10', 'Brno').",
    )
    postal_code: str | None = Field(
        default=None,
        description="Postal code extracted from the location field (e.g. '103 00').",
    )
    description: str = Field(
        default="",
        description="Truncated description preview from the search results page.",
    )
    image_url: str | None = Field(
        default=None,
        description="Thumbnail image URL.",
    )
    views: int | None = Field(
        default=None,
        description="Number of views (e.g. 90 from '90 x').",
    )
    date: str | None = Field(
        default=None,
        description="Listing date as displayed (e.g. '20.6. 2026').",
    )
    category: str | None = Field(
        default=None,
        description="Category extracted from the listing URL subdomain (e.g. 'nabytek').",
    )


# All available Bazos.cz category codes, as they appear in the search form.
BAZOS_CATEGORIES = [
    "www",  # All categories
    "auto",
    "deti",
    "dum",
    "elektro",
    "foto",
    "hudba",
    "knihy",
    "mobil",
    "motorky",
    "nabytek",
    "obleceni",
    "pc",
    "prace",
    "reality",
    "sluzby",
    "sport",
    "stroje",
    "vstupenky",
    "zvirata",
    "ostatni",
]


class BazosSearchParams(BaseModel):
    """Parameters for a Bazos search request."""

    query: str = Field(description="Search keyword(s).")
    category: str = Field(
        default="www",
        description="Category code (e.g. 'nabytek', 'auto'). 'www' searches all categories.",
    )
    location: str = Field(
        default="",
        description="Postal code or city name to filter by location.",
    )
    radius_km: int = Field(
        default=0,
        description="Search radius in km from the location. 0 means no location filter.",
    )
    price_min: int | None = Field(
        default=None,
        description="Minimum price in CZK.",
    )
    price_max: int | None = Field(
        default=None,
        description="Maximum price in CZK.",
    )
    max_pages: int = Field(
        default=1,
        ge=1,
        le=50,
        description="Maximum number of result pages to fetch (20 listings per page).",
    )


class BazosSearchResult(BaseModel):
    """Container for Bazos search results."""

    query: str
    category: str
    total_count: int | None = Field(
        default=None,
        description="Total number of matching listings reported by Bazos.",
    )
    listings: list[BazosListing] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Query Planner schemas
# ---------------------------------------------------------------------------


class PlannerConstraints(BaseModel):
    """Constraints extracted from a natural language query.

    Only includes fields that Bazos can actually filter on (price, location).
    Product-specific constraints (e.g. storage, weight) belong in
    ``PlannerResult.semantic_attributes`` for future semantic ranking.
    """

    price_min: int | None = Field(
        default=None,
        description="Minimum price in CZK.",
    )
    price_max: int | None = Field(
        default=None,
        description="Maximum price in CZK.",
    )
    location: str | None = Field(
        default=None,
        description="City name or postal code for location filtering.",
    )
    radius_km: int | None = Field(
        default=None,
        description="Search radius in km from the location.",
    )


class PlannerResult(BaseModel):
    """Output of the query planner.

    Produced by an LLM that analyses a user's natural language query and
    generates structured retrieval instructions for the Bazos crawler.
    """

    category: str | None = Field(
        default=None,
        description=(
            "Bazos category code (e.g. 'nabytek', 'auto'). "
            "None if the category cannot be determined."
        ),
    )
    retrieval_queries: list[str] = Field(
        description=(
            "Czech search keywords for bazos.cz. "
            "1–8 queries depending on specificity of the user request."
        ),
        min_length=1,
        max_length=8,
    )
    constraints: PlannerConstraints = Field(default_factory=PlannerConstraints)
    semantic_attributes: list[str] = Field(
        default_factory=list,
        description=(
            "Descriptive attributes for future semantic ranking "
            "(e.g. 'šedá', 'malý byt', 'lehký')."
        ),
    )
