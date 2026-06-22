"""Query planner: turns natural language into structured retrieval instructions.

Uses an LLM (via Ollama) to decompose, expand, and extract constraints from
a user's search query.  Produces a ``PlannerResult`` that can be translated
into one or more ``BazosSearchParams`` for the crawler.
"""

from __future__ import annotations

import json
import logging

from llm_client import OllamaClient, OllamaError
from prompts import PLANNER_SYSTEM_PROMPT
from schemes import BAZOS_CATEGORIES, PlannerConstraints, PlannerResult

logger = logging.getLogger(__name__)

MAX_RETRIEVAL_QUERIES = 8


class PlannerError(Exception):
    """Raised when the planner cannot produce a valid result."""


class QueryPlanner:
    """Plans retrieval strategies from natural language queries.

    Requires a running Ollama instance with the configured model.
    """

    def __init__(self, client: OllamaClient | None = None) -> None:
        self._client = client or OllamaClient()

    async def plan(self, user_query: str) -> PlannerResult:
        """Analyse a user query and produce a retrieval plan.

        Args:
            user_query: Free-form natural language search query.

        Returns:
            A validated ``PlannerResult`` ready for the crawler.

        Raises:
            PlannerError: If the LLM is unreachable or returns unparseable output.
        """
        messages = [
            {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
            {"role": "user", "content": user_query},
        ]

        try:
            raw = await self._client.chat(messages, json_mode=True)
        except OllamaError as exc:
            raise PlannerError(f"LLM call failed: {exc}") from exc

        return self._parse_response(raw)

    # ------------------------------------------------------------------

    @staticmethod
    def _parse_response(raw: str) -> PlannerResult:
        """Parse and validate the LLM's JSON response.

        Applies sanitisation:
        - Strips markdown fences if the LLM wraps the JSON in them.
        - Validates category against known Bazos categories.
        - Caps retrieval_queries at MAX_RETRIEVAL_QUERIES.
        """
        # Strip markdown code fences that some models add despite instructions.
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            # Remove opening fence (with optional language tag).
            first_newline = cleaned.index("\n")
            cleaned = cleaned[first_newline + 1 :]
        if cleaned.endswith("```"):
            cleaned = cleaned[: cleaned.rfind("```")]
        cleaned = cleaned.strip()

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise PlannerError(
                f"LLM returned invalid JSON: {exc}\nRaw response:\n{raw}"
            ) from exc

        # --- Sanitise fields before Pydantic validation ---

        # Validate category.
        category = data.get("category")
        if category and category not in BAZOS_CATEGORIES:
            logger.warning(
                "LLM returned unknown category '%s', setting to None", category
            )
            data["category"] = None

        # Cap queries.
        queries = data.get("retrieval_queries", [])
        if len(queries) > MAX_RETRIEVAL_QUERIES:
            logger.warning(
                "LLM returned %d queries, capping to %d",
                len(queries),
                MAX_RETRIEVAL_QUERIES,
            )
            data["retrieval_queries"] = queries[:MAX_RETRIEVAL_QUERIES]

        # Ensure constraints is a dict (some models may omit it).
        if "constraints" not in data or data["constraints"] is None:
            data["constraints"] = {}

        try:
            return PlannerResult(**data)
        except Exception as exc:
            raise PlannerError(
                f"Failed to validate planner output: {exc}\nParsed data:\n{data}"
            ) from exc
