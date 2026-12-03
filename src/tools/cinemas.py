"""Cinemas of a city."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.args import City, Limit, Page
from ..services.core import fold, page_of


@tool("Cinemas")
async def ct_cinemas(
    city: City = None,
    query: Annotated[str | None, Field(description="Part of the cinema name, e.g. 'کورش', 'ایران مال'.")] = None,
    min_rate: Annotated[float | None, Field(ge=0, le=5, description="Minimum cinema rate out of 5.")] = None,
    facility: Annotated[
        str | None,
        Field(
            description="Required facility key: parking, elevator, buffet, restaurant, coffee_shop, foodcourt, disabled_access, atm, internet, card_reader, print_ticket."
        ),
    ] = None,
    page: Page = 1,
    limit: Limit = 10,
) -> dict[str, Any]:
    """Cinemas of a city (or all Iran) with rate out of 5, address and facilities; sorted by the site's popularity weight.

    Next: ct_cinema (a cinema's films and sessions), ct_reviews with kind='cinema'.
    """
    place = (await core.resolve_city(city)).unwrap()
    rows = (await core.city_cinemas(place["id"] if place else None)).unwrap()
    if query:
        wanted = fold(query)
        rows = [row for row in rows if wanted in fold(row["name"])]
    if min_rate:
        rows = [row for row in rows if (row["rate"] or 0) >= min_rate]
    if facility:
        rows = [row for row in rows if facility in row["facilities"]]
    chosen, next_page = page_of(rows, page, limit)
    return {
        "title": f"سینماهای {place['name_fa']}" if place else "سینماها",
        "total": len(rows),
        "cinemas": chosen,
        "next_page": next_page,
    }
