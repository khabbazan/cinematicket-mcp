"""One cinema: details, its sub-ratings and everything it is showing."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services import core, offers
from ..services.args import Date, Limit, Page
from ..services.core import SITE, cinema_sessions, fold, page_of
from ..services.format import persian_digits
from .sessions import BASIS, clock_text, filter_sessions, resolve_date, summary

ASPECTS = {
    "video": "تصویر", "audio": "صدا", "hall_quality": "کیفیت سالن", "cleaning": "نظافت", "service": "خدمات",
    "customer_orientation": "مشتری‌مداری", "facilities": "امکانات", "access": "دسترسی",
}  # fmt: skip


@tool("Cinema sessions")
async def ct_cinema(
    cinema_id: Annotated[int, Field(description="The cinema id from ct_cinemas (the number in /cinema/detail/<id>).")],
    movie: Annotated[str | None, Field(description="Only this film: part of its name.")] = None,
    date: Date = None,
    from_time: Annotated[str | None, Field(description="Earliest start 'HH:MM'.")] = None,
    to_time: Annotated[str | None, Field(description="Latest start 'HH:MM'.")] = None,
    only_available: Annotated[bool, Field(description="Hide sold-out and not-yet-on-sale sessions.")] = False,
    max_price: Annotated[int | None, Field(ge=0, description="Highest ticket price in Toman.")] = None,
    page: Page = 1,
    limit: Limit = 10,
) -> dict[str, Any]:
    """What a cinema shows: its sessions by film and hour with price in Toman, availability and booking links, plus its rate breakdown.

    The `note` carries the sub-ratings (picture, sound, cleanliness...) out of 5. Next: give the user a `لینک رزرو` link, or
    ct_reviews with kind='cinema'.
    """
    detail = (await core.cinema_detail(cinema_id)).unwrap()
    cinema = detail["cinema"]
    rows = filter_sessions(
        cinema_sessions(detail),
        day=resolve_date(date), from_time=clock_text(from_time), to_time=clock_text(to_time), only_available=only_available, max_price=max_price,
    )  # fmt: skip
    if movie:
        rows = [row for row in rows if fold(movie) in fold(row["movie"])]
    chosen, next_page = page_of(rows, page, limit)
    aspects = " — ".join(
        f"{label}: {persian_digits(round(detail['rates'][key], 1))}"
        for key, label in ASPECTS.items()
        if detail.get("rates", {}).get(key)
    )
    head = (
        persian_digits(
            f"{cinema['name_fa']} (امتیاز {round(cinema['rate'], 1)} از 5 از {cinema.get('rate_count') or 0} رأی)"
        )
        if cinema.get("rate")
        else cinema["name_fa"]
    )
    return {
        "title": f"{head} — {cinema.get('address') or ''}".strip(" —"),
        "with_movie": True,
        "total": len(rows),
        "sessions": chosen,
        "next_page": next_page,
        "note": " ".join(
            part for part in (summary(rows) if rows else "", f"امتیازها: {aspects}." if aspects else "", BASIS) if part
        ),
        "web_url": f"{SITE}/cinema/detail/{cinema_id}",
        "follow_up": offers.sessions(chosen, subject="", city=True, only_available=only_available, cinema=True),
    }
