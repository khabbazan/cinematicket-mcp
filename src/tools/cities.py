"""Find a city id."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.args import Page
from ..services.core import fold, page_of


@tool("Find cities")
async def ct_cities(
    query: Annotated[
        str | None, Field(description="Part of a city name (Persian or English); empty lists all.")
    ] = None,
    page: Page = 1,
) -> dict[str, Any]:
    """The cities Cinematicket sells tickets in (187), with ids and provinces. Other tools also accept the plain name."""
    found = (await core.cities()).unwrap()
    if query:
        wanted = fold(query)
        found = [row for row in found if wanted in fold(row["name_fa"]) or wanted in fold(row["name_en"])]
    chosen, next_page = page_of(found, page, 40)
    return {
        "count": len(found),
        "cities": [
            {"id": row["id"], "name": row["name_fa"], "name_en": row["name_en"], "province": row["province"]["name_fa"]}
            for row in chosen
        ],
        "next_page": next_page,
    }
