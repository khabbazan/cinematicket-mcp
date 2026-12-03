"""Shared helpers: Persian text folding, cached reference data (cities, a city's cinemas, movie showtimes), the
session availability rule, booking links and card builders. Tool modules import from here; nothing here is a tool."""

import re
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

from .format import rial_to_toman
from .http import SITE, api, next_page
from .result import Err, Ok, Result

# ---------------------------------------------------------------- text

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_FOLD = str.maketrans(
    {"ي": "ی", "ى": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه", "ہ": "ه", "أ": "ا", "إ": "ا", "آ": "ا", "‌": " "}
)
_MARKS = re.compile("[ً-ٰٟ‏‎‪-‮]")
_TAGS = re.compile(r"<[^>]+>")


def fold(text: Any) -> str:
    """Normalise Persian/Arabic letter variants, digits, ZWNJ and case so 'خانوادگي' == 'خانوادگی' and '۱۴۰۰' == '1400'."""
    folded = _MARKS.sub("", str(text or "")).translate(_DIGITS).translate(_FOLD).lower()
    return re.sub(r"\s+", " ", folded).strip()


def strip_html(html: Any) -> str:
    """Plain text from the site's HTML descriptions."""
    text = re.sub(r"<(br|/p)\s*/?>", "\n", str(html or ""))
    text = _TAGS.sub("", text).replace("&nbsp;", " ").replace("&quot;", '"').replace("&amp;", "&")
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", text)).strip()


def ascii_digits(text: Any) -> str:
    """Persian / Arabic digits to ASCII, nothing else changed."""
    return str(text or "").translate(_DIGITS)


def jalali_to_iso(text: str) -> str:
    """'1405-09-14' (Jalali, digits already ASCII) -> '2026-12-05'; the input is returned unchanged when it is not a date."""
    match = re.fullmatch(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text.strip())
    if not match:
        return text
    jy, jm, jd = (int(part) for part in match.groups())
    jy += 1595
    days = (
        -355668
        + 365 * jy
        + (jy // 33) * 8
        + ((jy % 33) + 3) // 4
        + jd
        + ((jm - 1) * 31 if jm < 7 else (jm - 7) * 30 + 186)
    )
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    months = (
        0,
        31,
        29 if (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0 else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    )
    gm = 0
    while gm < 12 and gd > months[gm + 1]:
        gd -= months[gm + 1]
        gm += 1
    return f"{gy:04d}-{gm + 1:02d}-{gd:02d}"


def to_integer(text: Any) -> int | None:
    """'۳٬۵۰۰ تومان' -> 3500; None when there are no digits."""
    digits = "".join(character for character in str(text or "").translate(_DIGITS) if character.isdigit())
    return int(digits) if digits else None


# ---------------------------------------------------------------- time and cache

_CACHE: dict[str, tuple[float, Any]] = {}
HOUR = 3600
TEHRAN = timezone(timedelta(hours=3, minutes=30))


async def cached[T](key: str, time_to_live: float, make: Callable[[], Awaitable[Result[T]]]) -> Result[T]:
    """Cache the `Ok` value of `make` for `time_to_live` seconds; an `Err` is returned as is and never cached."""
    hit = _CACHE.get(key)
    if hit and time.monotonic() - hit[0] < time_to_live:
        return Ok(hit[1])
    result = await make()
    if isinstance(result, Ok):
        _CACHE[key] = (time.monotonic(), result.value)
    return result


def now() -> datetime:
    """The current time; tests replace it with a frozen clock."""
    return datetime.now(UTC)


def parse_time(text: Any) -> datetime | None:
    """The site's ISO stamps carry an offset ('2026-12-03T18:30:00+03:30'); returns an aware datetime."""
    try:
        value = datetime.fromisoformat(str(text))
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def page_of[T](items: list[T], page: int, limit: int) -> tuple[list[T], int | None]:
    """The `page` (1-based) of `limit` items, and the number of the next page, or None on the last page."""
    start = (max(page, 1) - 1) * limit
    return items[start : start + limit], max(page, 1) + 1 if len(items) > start + limit else None


# ---------------------------------------------------------------- reference data: cities and a city's cinemas


async def cities() -> Result[list[dict[str, Any]]]:
    """All 187 cities with ids (name_fa, name_en, province); cached for an hour."""

    async def load() -> Result[list[dict[str, Any]]]:
        match await api("geo/cities"):
            case Err() as error:
                return error
            case Ok(data):
                return Ok(data.get("results", []) if isinstance(data, dict) else [])

    return await cached("cities", HOUR, load)


async def resolve_city(text: str | int | None) -> Result[dict[str, Any] | None]:
    """A city id or name ('تهران', 'Mashhad') to its record; None for no city; an `Err` that lists close names."""
    if text in (None, "", "all", "همه", "سراسر ایران"):
        return Ok(None)
    match await cities():
        case Err() as error:
            return error
        case Ok(rows):
            wanted = fold(text)
            squeeze = wanted.replace(" ", "")  # «بندرعباس» == «بندر عباس»
            for row in rows:
                names = (fold(row["name_fa"]), fold(row["name_en"]))
                if wanted == str(row["id"]) or wanted in names or squeeze in (n.replace(" ", "") for n in names):
                    return Ok(row)
            close = [row["name_fa"] for row in rows if wanted and wanted in fold(row["name_fa"])][:8]
            hint = f" Close matches: {', '.join(close)}." if close else " Use ct_cities to find the name."
            return Err(f"No city called '{text}'.{hint}")


def cinema_card(row: dict[str, Any]) -> dict[str, Any]:
    """A compact cinema: id, name, address, rate, facilities, link."""
    thumbnail = row.get("thumbnail") or {}
    return {
        "id": row["id"],
        "name": row.get("name_fa"),
        "address": row.get("address"),
        "rate": round(row["rate"], 1) if row.get("rate") else None,
        "rate_count": row.get("rate_count"),
        "facilities": row.get("facility") or [],
        "image": thumbnail.get("desktop_url"),
        "url": f"{SITE}/cinema/detail/{row['id']}",
    }


async def city_cinemas(city_id: int | None) -> Result[list[dict[str, Any]]]:
    """Every cinema of a city (or of all Iran when None), following the cursor pages; cached for an hour."""

    async def load() -> Result[list[dict[str, Any]]]:
        params = [("page_size", "100")] + ([("city", str(city_id))] if city_id else [])
        rows: list[dict[str, Any]] = []
        match await api("cinematicket/home/cinemas/", params):
            case Err() as error:
                return error
            case Ok(page):
                pass
        for _ in range(40):
            rows += page.get("results", [])
            if not page.get("next"):
                break
            match await next_page(page["next"]):
                case Err() as error:
                    return error if not rows else Ok([cinema_card(row) for row in rows])
                case Ok(page):
                    pass
        return Ok([cinema_card(row) for row in rows])

    return await cached(f"cinemas:{city_id}", HOUR, load)


# ---------------------------------------------------------------- movies and showtimes


def poster(movie: dict[str, Any]) -> str | None:
    """The best small poster URL of a movie record (thumbnail first)."""
    for key in ("poster_thumbnail", "poster"):
        value = movie.get(key) or {}
        if value.get("desktop_url"):
            return value["desktop_url"]
    return None


def movie_card(row: dict[str, Any]) -> dict[str, Any]:
    """A compact movie: id, title, type, genres, rate (out of 5) with its count, directors, poster, link."""
    rate = row.get("movie_rate")
    return {
        "id": row["id"],
        "title": row.get("name"),
        "en_title": row.get("en_name"),
        "type": row.get("type"),
        "genres": [genre["name"] for genre in row.get("genres") or []],
        "rate": round(rate, 1) if rate else None,
        "rates_count": row.get("rates_count") or row.get("rate_count") or 0,
        "directors": [director["full_name"] for director in row.get("directors") or []],
        "poster": poster(row),
        "url": f"{SITE}/movie/detail/{row['id']}",
    }


async def movie_detail(movie_id: int) -> Result[dict[str, Any]]:
    """A movie with its showtimes (`cinemas`: days -> cinemas -> halls -> sessions); cached for a minute."""

    async def load() -> Result[dict[str, Any]]:
        match await api(f"cinematicket/home/movies/{movie_id}/"):
            case Err() as error:
                return error
            case Ok(data):
                return Ok(data) if isinstance(data, dict) and "movie" in data else Err("Movie not found.", 404)

    return await cached(f"movie:{movie_id}", 60, load)


SOLD_OUT_BADGE = "تکمیل ظرفیت"


def booking_url(session: dict[str, Any]) -> str:
    """The page where the seat choice (and the purchase) starts, exactly as the site's own button links to it."""
    base = f"{SITE}/ticket/choose-seat/init/{session.get('driver')}/{session['id']}"
    return f"{base}/festival" if session.get("festival_id") else base


def session_status(session: dict[str, Any], at: datetime) -> str:
    """One of past, sold_out, not_on_sale, bookable. The seat map needs a login, so no seat count is claimed:
    the site marks a session full by `remaining_capacity == 0` or the badge «تکمیل ظرفیت», and that is the rule used."""
    start = parse_time(session.get("start_at"))
    if start and start < at:
        return "past"
    if session.get("remaining_capacity") == 0 or session.get("badge") == SOLD_OUT_BADGE:
        return "sold_out"
    on_sale = parse_time(session.get("sale_start_at"))
    if (on_sale and on_sale > at) or session.get("can_order") is False:
        return "not_on_sale"
    return "bookable"


def session_card(
    session: dict[str, Any], *, cinema: dict[str, Any], hall: dict[str, Any], movie: dict[str, Any] | None = None
) -> dict[str, Any]:
    """A showtime as the tools return it: when, where, price in Toman, availability status and the booking link."""
    status = session_status(session, now())
    seats = session.get("remaining_capacity")
    card: dict[str, Any] = {
        "id": session["id"],
        "movie": movie["name"] if movie else None,
        "movie_id": movie["id"] if movie else None,
        "movie_url": f"{SITE}/movie/detail/{movie['id']}" if movie else None,
        "cinema": cinema.get("name_fa") or cinema.get("name"),
        "cinema_id": cinema["id"],
        "cinema_url": f"{SITE}/cinema/detail/{cinema['id']}",
        "hall": hall.get("name"),
        "date": str(session["start_at"])[:10],
        "time": str(session["start_at"])[11:16],
        "price_min": rial_to_toman(session.get("min_price")),
        "price_max": rial_to_toman(session.get("max_price")),
        "status": status,
        "seats_left": seats if isinstance(seats, int) and seats > 0 else None,
        "discount_percent": round((session["discount_campaign"] or {}).get("discount_percent", 0) * 100)
        if isinstance(session.get("discount_campaign"), dict)
        else None,
        "sale_starts": session.get("sale_start_at") if status == "not_on_sale" else None,
        "book_url": booking_url(session) if status in ("bookable", "not_on_sale") else None,
    }
    return card


def movie_sessions(detail: dict[str, Any]) -> list[dict[str, Any]]:
    """Every session of a movie detail answer as flat cards (all cities), ordered by day, cinema and time."""
    movie = detail["movie"]
    rows = []
    for day in detail.get("cinemas") or []:
        for entry in day.get("cinemas") or []:
            cinema = entry["cinema"]
            for hall in (entry.get("halls") or {}).values():
                for session in hall.get("sessions") or []:
                    rows.append(session_card(session, cinema=cinema, hall=hall, movie=movie))
    rows.sort(key=lambda row: (row["date"], row["cinema"] or "", row["time"]))
    return rows


def cinema_sessions(detail: dict[str, Any]) -> list[dict[str, Any]]:
    """Every session of a cinema detail answer as flat cards, ordered by day, movie and time."""
    cinema = detail["cinema"]
    rows = []
    for day in detail.get("movies") or []:
        for entry in day.get("movies") or []:
            for hall in (entry.get("halls") or {}).values():
                for session in hall.get("sessions") or []:
                    rows.append(session_card(session, cinema=cinema, hall=hall, movie=entry["movie"]))
    rows.sort(key=lambda row: (row["date"], row["movie"] or "", row["time"]))
    return rows


async def cinema_detail(cinema_id: int) -> Result[dict[str, Any]]:
    """A cinema with its coming sessions grouped by day; cached for a minute."""

    async def load() -> Result[dict[str, Any]]:
        match await api(f"cinematicket/home/cinemas/{cinema_id}/"):
            case Err() as error:
                return error
            case Ok(data):
                return Ok(data) if isinstance(data, dict) and "cinema" in data else Err("Cinema not found.", 404)

    return await cached(f"cinema:{cinema_id}", 60, load)
