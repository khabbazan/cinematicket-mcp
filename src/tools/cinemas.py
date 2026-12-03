"""Cinemas of a city."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services import core, offers
from ..services.args import City, Limit, Page
from ..services.core import fold, page_of
from ..services.format import persian_digits
from ..services.showing import annotate_cinemas, failed_note

SCAN = 40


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
    only_showing: Annotated[
        bool, Field(description="Keep only cinemas that have films on screen now (checks the first 40 matches).")
    ] = False,
    page: Page = 1,
    limit: Limit = 10,
) -> dict[str, Any]:
    """Cinemas of a city (or all Iran) with linked name, rate out of 5, address, facilities and how many films they show now.

    Sorted by the site's popularity weight. `only_showing` keeps the cinemas that have films on screen (it checks the
    first 40 matches, a note says so). Next: ct_cinema (a cinema's films and sessions), ct_reviews with kind='cinema'.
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
    note = None
    if only_showing:
        candidates = len(rows)
        checked, failed = await annotate_cinemas(rows[:SCAN])
        rows = [row for row in checked if row["films_showing"]]
        note = (
            " ".join(
                part
                for part in (
                    f"فقط {persian_digits(SCAN)} سینمای اول بررسی شد؛ با `query` یا `min_rate` نتایج را محدودتر کن."
                    if candidates > SCAN
                    else "",
                    failed_note(failed, "سینما") or "",
                )
                if part
            )
            or None
        )
    chosen, next_page = page_of(rows, page, limit)
    if not only_showing:
        chosen, failed = await annotate_cinemas(chosen)
        note = failed_note(failed, "سینما")
    return {
        "title": f"سینماهای {place['name_fa']}" if place else "سینماها",
        "total": len(rows),
        "cinemas": chosen,
        "next_page": next_page,
        "note": note,
        "follow_up": offers.cinemas(chosen, city=bool(place), only_showing=only_showing),
    }
