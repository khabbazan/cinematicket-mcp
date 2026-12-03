"""Movie search: by text, category, type, genre, rate and (optionally) which films have showtimes in a city."""

from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.args import City, Limit, Page
from ..services.core import page_of
from ..services.format import persian_digits
from ..services.movies import filter_cards, list_movies
from ..services.showing import annotate_movies, failed_note
from .categories import resolve_category_query

SCAN = 30  # films checked for showtimes when the list is filtered to what is showing


@tool("Search movies")
async def ct_search_movies(
    query: Annotated[str | None, Field(description="Part of the film name (Persian), e.g. 'حاشیه'.")] = None,
    city: City = None,
    category: Annotated[
        str | None,
        Field(description="Category name or id from ct_categories, e.g. 'فیلم ایرانی', 'تئاتر', 'تئاتر کودک'."),
    ] = None,
    type: Annotated[
        Literal["cinema", "theater", "concert", "any"] | None,
        Field(
            description="Kind of event. Left out: films only when neither `query` nor `category` is given, otherwise plays and concerts are included too."
        ),
    ] = None,
    genre: Annotated[str | None, Field(description="Genre word, e.g. 'کمدی', 'اجتماعی', 'کودک'.")] = None,
    min_rate: Annotated[float | None, Field(ge=0, le=5, description="Minimum site rate out of 5.")] = None,
    min_votes: Annotated[
        int, Field(ge=0, description="Minimum number of voters, to ignore films with a handful of votes.")
    ] = 0,
    only_available: Annotated[
        bool,
        Field(description="Keep only films that still have a bookable showtime (in `city` when one is given)."),
    ] = False,
    sort: Annotated[
        Literal["popular", "rate"], Field(description="'popular' = most voters first, 'rate' = highest rate first.")
    ] = "popular",
    with_posters: Annotated[bool, Field(description="Attach the posters of the rows as images, in row order.")] = True,
    page: Page = 1,
    limit: Limit = 10,
) -> dict[str, Any]:
    """Search films, plays and concerts by name, category (e.g. 'تئاتر کودک'), type, genre and rate, optionally in one city.

    Every row says whether the film is showing now (from its showtimes: anywhere, or in `city`) and its rate out of 5,
    with its image and a linked title. With `city` (or `only_available`) only films that have showtimes are kept, and
    only the ~30 most popular matches are checked (a note says so); without them the catalogue is listed, which also
    holds films that are not showing. After the table ask the user whether they want the audience's comment summary
    (ct_reviews) or the free showtimes with booking links (ct_sessions) of a film.
    """
    category_id, category_kind = (await resolve_category_query(category)).unwrap()
    if category_kind and type is None:
        type = category_kind
    place = (await core.resolve_city(city)).unwrap()
    if type is None:
        type = "any" if (query or category_id) else "cinema"
    kind = None if type == "any" else type
    cards = (await list_movies(query, category_id, kind)).unwrap()
    cards = filter_cards(cards, genre=genre, min_rate=min_rate, min_votes=min_votes)
    cards.sort(
        key=lambda c: (c["rate"] or 0, c["rates_count"]) if sort == "rate" else (c["rates_count"], c["rate"] or 0),
        reverse=True,
    )
    note = None
    cinema_ids = {c["id"] for c in (await core.city_cinemas(place["id"])).unwrap()} if place else None
    if place or only_available:
        checked, candidates = cards[:SCAN], len(cards)
        shown, failed = await annotate_movies(checked, cinema_ids, only_available)
        cards = [card for card in shown if card["showing"]]
        notes = []
        if candidates > SCAN:
            notes.append(f"فقط {persian_digits(SCAN)} فیلم پرطرفدار بررسی شد؛ برای فیلم دیگر نام آن را در `query` بده.")
        notes.append(failed_note(failed) or "")
        note = " ".join(part for part in notes if part) or None
    chosen, next_page = page_of(cards, page, limit)
    if not (place or only_available):
        chosen, failed = await annotate_movies(chosen, None)
        note = failed_note(failed)
    return {
        "title": " · ".join(part for part in (place["name_fa"] if place else None, category, query, genre) if part)
        or "فیلم‌ها",
        "total": len(cards),
        "movies": chosen,
        "next_page": next_page,
        "note": note,
        "posters": [card["poster"] for card in chosen if card.get("poster")] if with_posters else None,
    }
