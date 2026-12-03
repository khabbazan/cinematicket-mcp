"""Showtimes of one movie: by city, cinema, day and hour, with availability and booking links."""

import re
from datetime import timedelta
from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.args import City, Date, Limit, Page
from ..services.core import SITE, fold, jalali_to_iso, movie_sessions, page_of, poster
from ..services.format import persian_digits

BASIS = (
    "جای خالی: سامانه تعداد صندلی خالی را بدون ورود به حساب نمی‌دهد؛ «قابل رزرو» یعنی سانس تکمیل ظرفیت نشده و فروشش "
    "شروع شده است. نقشهٔ صندلی‌ها را در صفحهٔ رزرو ببینید."
)


def resolve_date(text: str | None) -> str | None:
    """'today' / 'tomorrow' / YYYY-MM-DD to YYYY-MM-DD (Tehran time); None for every day."""
    if not text:
        return None
    text = core.ascii_digits(text)
    local = core.now().astimezone(core.TEHRAN)
    if text.strip().lower() in ("today", "امروز"):
        return local.strftime("%Y-%m-%d")
    if text.strip().lower() in ("tomorrow", "فردا"):
        return (local + timedelta(days=1)).strftime("%Y-%m-%d")
    return jalali_to_iso(text.strip()[:10]) if text.strip()[:4] < "1700" else text.strip()[:10]


def clock_text(text: str | None) -> str | None:
    """'۹:۰۰' / '9:00' / '19.30' -> '09:00' / '19:30' so string comparison with session times works."""
    if not text:
        return None
    parts = re.split(r"[:.٫]", core.ascii_digits(text).strip())
    return f"{int(parts[0]):02d}:{int(parts[1]) if len(parts) > 1 and parts[1] else 0:02d}"


def filter_sessions(
    rows: list[dict[str, Any]],
    *,
    day: str | None,
    from_time: str | None,
    to_time: str | None,
    only_available: bool,
    max_price: int | None,
    cinema_ids: set[int] | None = None,
    cinema_text: str | None = None,
) -> list[dict[str, Any]]:
    """Drop past sessions and apply the day, hour, availability, price and cinema filters."""
    kept = []
    for row in rows:
        if row["status"] == "past" or (day and row["date"] != day):
            continue
        if cinema_ids is not None and row["cinema_id"] not in cinema_ids:
            continue
        if cinema_text and cinema_text not in fold(row["cinema"]):
            continue
        if (from_time and row["time"] < from_time) or (to_time and row["time"] > to_time):
            continue
        if only_available and row["status"] != "bookable":
            continue
        if max_price and (row["price_min"] or 0) > max_price:
            continue
        kept.append(row)
    return kept


def summary(rows: list[dict[str, Any]]) -> str:
    """One line of counts for the footer."""
    cinemas = {row["cinema_id"] for row in rows}
    bookable = sum(1 for row in rows if row["status"] == "bookable")
    sold = sum(1 for row in rows if row["status"] == "sold_out")
    return persian_digits(f"{len(rows)} سانس در {len(cinemas)} سینما: {bookable} قابل رزرو، {sold} تکمیل ظرفیت.")


@tool("Movie showtimes")
async def ct_sessions(
    movie_id: Annotated[int, Field(description="The movie id from ct_search_movies.")],
    city: City = None,
    cinema: Annotated[str | None, Field(description="Cinema id or part of its name, e.g. 'کورش'.")] = None,
    date: Date = None,
    from_time: Annotated[str | None, Field(description="Earliest start, 'HH:MM' 24h, e.g. '18:00'.")] = None,
    to_time: Annotated[str | None, Field(description="Latest start, 'HH:MM' 24h, e.g. '22:30'.")] = None,
    only_available: Annotated[bool, Field(description="Hide sold-out and not-yet-on-sale sessions.")] = False,
    max_price: Annotated[int | None, Field(ge=0, description="Highest ticket price in Toman.")] = None,
    sort: Annotated[
        Literal["time", "price"], Field(description="'time' = by day, cinema, hour; 'price' = cheapest first.")
    ] = "time",
    with_poster: Annotated[bool, Field(description="Attach the film's poster as an image.")] = True,
    page: Page = 1,
    limit: Limit = 10,
) -> dict[str, Any]:
    """Upcoming showtimes of a movie by city, cinema, day and hour, with price in Toman, availability and the booking link.

    Each row says whether the session is bookable, sold out (تکمیل ظرفیت), or not on sale yet, and carries the link that
    opens the seat selection on cinematicket.org (`لینک رزرو` column). Seat counts are not public: the answer never claims a number
    of free seats. Past sessions are dropped. Next: give the user the `لینک رزرو` link of the chosen session.
    """
    place = (await core.resolve_city(city)).unwrap()
    detail = (await core.movie_detail(movie_id)).unwrap()
    cinema_ids = {c["id"] for c in (await core.city_cinemas(place["id"])).unwrap()} if place else None
    id_filter = {int(cinema)} if cinema and cinema.strip().isdigit() else None
    rows = filter_sessions(
        movie_sessions(detail),
        day=resolve_date(date),
        from_time=clock_text(from_time),
        to_time=clock_text(to_time),
        only_available=only_available,
        max_price=max_price,
        cinema_ids=id_filter if id_filter else cinema_ids,
        cinema_text=None if id_filter or not cinema else fold(cinema),
    )
    if sort == "price":
        rows.sort(key=lambda row: (row["price_min"] or 10**12, row["date"], row["time"]))
    chosen, next_page = page_of(rows, page, limit)
    movie = detail["movie"]
    return {
        "title": f"سانس‌های «{movie['name']}»" + (f" در {place['name_fa']}" if place else ""),
        "total": len(rows),
        "sessions": chosen,
        "next_page": next_page,
        "note": f"{summary(rows)} {BASIS}" if rows else BASIS,
        "web_url": f"{SITE}/movie/detail/{movie_id}",
        "posters": [poster(movie)] if chosen and poster(movie) and with_poster else None,
    }
