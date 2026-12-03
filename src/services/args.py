"""Tool argument types shared by the tools: the same name means the same thing everywhere."""

from typing import Annotated

from pydantic import Field

City = Annotated[
    str | None,
    Field(
        description="City name or id: 'تهران', 'مشهد', 'Shiraz' or 235. Empty means all Iran. Find ids with ct_cities."
    ),
]
Date = Annotated[
    str | None,
    Field(
        description="A day as YYYY-MM-DD (Gregorian, e.g. 2026-12-04), or 'today' / 'tomorrow'. Empty means every day."
    ),
]
Page = Annotated[int, Field(ge=1, description="1-based page of the result list; 10 rows per page by default.")]
Limit = Annotated[int, Field(ge=1, le=10, description="Rows per page (at most 10, default 10).")]
