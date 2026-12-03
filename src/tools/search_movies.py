"""Movie search: by text, category, type, genre, rate and (optionally) which films have showtimes in a city."""

import asyncio
from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.args import City, Limit, Page
from ..services.core import movie_sessions, page_of
from ..services.format import persian_digits
from ..services.movies import filter_cards, list_movies
from ..services.result import Ok
from .categories import resolve_category

SCAN = 20  # films checked for showtimes when a city is given


FAILED = "failed"


async def _showtimes(card: dict[str, Any], cinema_ids: set[int], only_available: bool) -> dict[str, Any] | str | None:
    """The card with `sessions_in_city` (bookable ones when `only_available`); None when it has none; FAILED when
    the site could not be asked (rate limit, network), which must not look like «no showtimes»."""
    match await core.movie_detail(card["id"]):
        case Ok(detail):
            rows = [
                row
                for row in movie_sessions(detail)
                if row["cinema_id"] in cinema_ids
                and row["status"] in (("bookable",) if only_available else ("bookable", "sold_out", "not_on_sale"))
            ]
            return {**card, "sessions_in_city": len(rows)} if rows else None
        case _:
            return FAILED


@tool("Search movies")
async def ct_search_movies(
    query: Annotated[str | None, Field(description="Part of the film name (Persian), e.g. 'حاشیه'.")] = None,
    city: City = None,
    category: Annotated[
        str | None, Field(description="Category name or id from ct_categories, e.g. 'فیلم ایرانی', 'تئاتر'.")
    ] = None,
    type: Annotated[
        Literal["cinema", "theater", "concert", "any"],
        Field(
            description="Kind of event. Default 'cinema' (films), unless a `category` is given; 'any' mixes plays and concerts in."
        ),
    ] = "cinema",
    genre: Annotated[str | None, Field(description="Genre word, e.g. 'کمدی', 'اجتماعی', 'کودک'.")] = None,
    min_rate: Annotated[float | None, Field(ge=0, le=5, description="Minimum site rate out of 5.")] = None,
    min_votes: Annotated[
        int, Field(ge=0, description="Minimum number of voters, to ignore films with a handful of votes.")
    ] = 0,
    only_available: Annotated[
        bool, Field(description="With `city`: keep films that still have a bookable showtime there.")
    ] = False,
    sort: Annotated[
        Literal["popular", "rate"], Field(description="'popular' = most voters first, 'rate' = highest rate first.")
    ] = "popular",
    with_posters: Annotated[bool, Field(description="Attach the first three posters as images.")] = True,
    page: Page = 1,
    limit: Limit = 10,
) -> dict[str, Any]:
    """Search films, plays and concerts by name, category, type, genre and rate; with `city` only those that have showtimes there.

    Cards: title, type, genres, rate out of 5 with its voter count, directors, poster, link. Without `city` it lists the
    site's catalogue (it also holds films that are not showing; `only_available` needs `city`); with `city` only the most popular ~24 matches are
    checked for showtimes (a note says so). Next: ct_movie, ct_sessions, ct_reviews.
    """
    category_id = (await resolve_category(category)).unwrap()
    place = (await core.resolve_city(city)).unwrap()
    kind = None if type == "any" or (category_id and type == "cinema") else type
    cards = (await list_movies(query, category_id, kind)).unwrap()
    cards = filter_cards(cards, genre=genre, min_rate=min_rate, min_votes=min_votes)
    cards.sort(
        key=lambda c: (c["rate"] or 0, c["rates_count"]) if sort == "rate" else (c["rates_count"], c["rate"] or 0),
        reverse=True,
    )
    note = None
    if place:
        cinema_ids = {c["id"] for c in (await core.city_cinemas(place["id"])).unwrap()}
        checked, candidates = cards[:SCAN], len(cards)
        shown = await asyncio.gather(*(_showtimes(card, cinema_ids, only_available) for card in checked))
        failed = sum(1 for card in shown if card == FAILED)
        cards = [card for card in shown if card and card != FAILED]
        notes = []
        if candidates > SCAN:
            notes.append(f"فقط {persian_digits(SCAN)} فیلم پرطرفدار بررسی شد؛ برای فیلم دیگر نام آن را در `query` بده.")
        if failed:
            notes.append(
                f"{persian_digits(failed)} فیلم به‌خاطر محدودیت یا خطای سایت بررسی نشد؛ کمی بعد دوباره تلاش کن."
            )
        note = " ".join(notes) or None
    chosen, next_page = page_of(cards, page, limit)
    return {
        "title": " · ".join(part for part in (place["name_fa"] if place else None, category, query, genre) if part)
        or "فیلم‌ها",
        "total": len(cards),
        "movies": chosen,
        "next_page": next_page,
        "note": note,
        "posters": [card["poster"] for card in chosen if card.get("poster")] if with_posters else None,
    }
