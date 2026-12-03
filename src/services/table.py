"""Movie, showtime and cinema lists as Persian markdown tables, with a pagination footer and the unofficial notice.

`render` turns the dict a list tool returns into the text the agent shows as is. It gives `None` for an answer
without a list (one movie, reviews, cities...), which is sent as compact JSON instead.
"""

from datetime import date
from typing import Any

from .format import clock, format_toman, next_page_question, persian_digits, price_range

REPO = "github.com/khabbazan/cinematicket-mcp"
SIGNATURE = f"توجه: این نتایج به صورت غیر رسمی از منبع سینماتیکت بدست اومدند. {REPO}"
# Said in every tool description, prompt, resource and in the server instructions.
RULE = (
    "REQUIRED: every answer built from Cinematicket ends with this line, shown to the user word for word, never "
    f"summarized, shortened or dropped, even when you reformat the results or add your own notes: {SIGNATURE}"
)

STATUS_LABELS = {
    "bookable": "✅ قابل رزرو",
    "sold_out": "❌ تکمیل ظرفیت",
    "not_on_sale": "⏳ فروش هنوز شروع نشده",
    "past": "⌛ گذشته",
}
TYPE_LABELS = {"cinema": "سینما", "theater": "تئاتر", "concert": "کنسرت", "festival": "جشنواره", "other": "سایر"}
FACILITIES = {
    "parking": "پارکینگ", "elevator": "آسانسور", "buffet": "بوفه", "restaurant": "رستوران", "coffee_shop": "کافی‌شاپ",
    "foodcourt": "فودکورت", "atm": "خودپرداز", "disabled_access": "دسترسی معلولان", "internet": "اینترنت",
    "card_reader": "کارت‌خوان", "print_ticket": "چاپ بلیت", "book_shop": "کتاب‌فروشی", "carwash": "کارواش",
}  # fmt: skip
_TITLE_MAX = 34
_WEEKDAYS = ("دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه")
_MONTHS = (
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
)  # fmt: skip


def jalali(day: str) -> str:
    """'2026-12-03' -> «پنجشنبه ۱۲ آذر» (Gregorian to Jalali; the weekday comes from the Gregorian date)."""
    gy, gm, gd = (int(part) for part in day.split("-"))
    offsets = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + gd + offsets[gm - 1]
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    month, number = (1 + days // 31, 1 + days % 31) if days < 186 else (7 + (days - 186) // 30, 1 + (days - 186) % 30)
    return f"{_WEEKDAYS[date(gy, gm, gd).weekday()]} {persian_digits(number)} {_MONTHS[month - 1]}"


def _cell(value: object) -> str:
    """Text safe for a table cell: no pipes or line breaks."""
    return " ".join(str(value or "").replace("|", "/").split())


def _link(text: object, url: str | None) -> str:
    text = _cell(text).replace("[", "(").replace("]", ")")
    return f"[{text}]({url})" if url else text


def _short(title: str | None) -> str:
    title = title or ""
    return title if len(title) <= _TITLE_MAX else title[: _TITLE_MAX - 1].rstrip() + "…"


def _notice_row(columns: int, at: int) -> str:
    """A last table row holding the unofficial notice in column `at`: it stays when an agent reformats the table."""
    cells = [""] * columns
    cells[at] = SIGNATURE
    return "| " + " | ".join(cells) + " |"


def _table(header: list[str], rows: list[list[str]], notice_at: int = 1) -> str:
    keep = [index for index in range(len(header)) if index < 2 or any(row[index] for row in rows)]
    lines = ["| " + " | ".join(header[i] for i in keep) + " |", "|" + "|".join(["---"] * len(keep)) + "|"]
    lines += ["| " + " | ".join(row[i] for i in keep) + " |" for row in rows]
    lines.append(_notice_row(len(keep), min(notice_at, len(keep) - 1)))
    return "\n".join(lines)


def _rate(card: dict[str, Any]) -> str:
    if not card.get("rate"):
        return ""
    return persian_digits(f"{card['rate']} از 5 ({card.get('rates_count') or 0} رأی)")


def movies_table(cards: list[dict[str, Any]]) -> str:
    """Movies: title, the person's role (actor searches), type, genres, rate, director and, when asked for a city, its showtime count."""
    header = ["#", "فیلم", "نقش", "نوع", "ژانر", "امتیاز", "کارگردان", "سانس‌ها"]
    rows = []
    for number, card in enumerate(cards, 1):
        sessions = card.get("sessions_in_city")
        rows.append(
            [
                persian_digits(number),
                _link(_short(card["title"]), card.get("url"))
                + (f" ({card['en_title']})" if card.get("en_title") else ""),
                _cell(card.get("role")),
                TYPE_LABELS.get(card.get("type") or "", _cell(card.get("type"))),
                _cell("، ".join(card.get("genres") or [])),
                _rate(card),
                _cell("، ".join(card.get("directors") or [])),
                "" if sessions is None else persian_digits(f"{sessions} سانس"),
            ]
        )
    return _table(header, rows)


def sessions_table(rows_in: list[dict[str, Any]], *, with_movie: bool = False) -> str:
    """Showtimes: cinema (or movie), hall, day, time, price, availability and the booking link."""
    first = "فیلم" if with_movie else "سینما"
    header = ["#", first, "سالن", "روز", "ساعت", "قیمت (تومان)", "وضعیت", "رزرو"]
    rows = []
    for number, card in enumerate(rows_in, 1):
        status = STATUS_LABELS.get(card["status"], card["status"])
        if card.get("seats_left"):
            status += f" ({persian_digits(card['seats_left'])} صندلی)"
        if card.get("discount_percent"):
            status += f" 🏷{persian_digits(card['discount_percent'])}٪"
        name = card["movie"] if with_movie else card["cinema"]
        rows.append(
            [
                persian_digits(number),
                _cell(_short(name)),
                _cell(card.get("hall")),
                jalali(card["date"]),
                clock(f"{card['date']}T{card['time']}"),
                price_range(card.get("price_min"), card.get("price_max")),
                status,
                _link("رزرو", card.get("book_url")) if card.get("book_url") else "",
            ]
        )
    return _table(header, rows)


def cinemas_table(cards: list[dict[str, Any]]) -> str:
    """Cinemas: linked name, rate, address and facilities."""
    header = ["#", "سینما", "امتیاز", "آدرس", "امکانات"]
    rows = []
    for number, card in enumerate(cards, 1):
        rate = persian_digits(f"{card['rate']} از 5 ({card.get('rate_count') or 0} رأی)") if card.get("rate") else ""
        facilities = "، ".join(FACILITIES[name] for name in card.get("facilities", []) if name in FACILITIES)
        rows.append(
            [
                persian_digits(number),
                _link(card["name"], card.get("url")),
                rate,
                _cell(card.get("address")),
                facilities,
            ]
        )
    return _table(header, rows)


def box_office_table(cards: list[dict[str, Any]]) -> str:
    """Box office: movie, total sales (Toman), cinemas and show weeks."""
    header = ["#", "فیلم", "فروش کل (تومان)", "تعداد سینما", "هفته‌های اکران", "سال"]
    rows = []
    for number, card in enumerate(cards, 1):
        rows.append(
            [
                persian_digits(number),
                _link(_short(card["title"]), card.get("url")),
                format_toman(card.get("total_sale")),
                persian_digits(card.get("cinemas_count") or ""),
                persian_digits(card.get("show_weeks") or ""),
                persian_digits(card.get("release_year") or ""),
            ]
        )
    return _table(header, rows)


_SECTIONS = {
    "movies": movies_table,
    "sessions": sessions_table,
    "cinemas": cinemas_table,
    "box_office": box_office_table,
}


def _footer(data: dict[str, Any]) -> list[str]:
    """Counts, notes and how to reach the next page."""
    lines = []
    if data.get("total") is not None:
        lines.append(f"**تعداد کل:** {persian_digits(data['total'])}")
    for key, mark in (("note", "ℹ️"), ("caveat", "⚠️")):
        if data.get(key):
            lines.append(f"{mark} {data[key]}")
    if data.get("next_page"):
        lines.append("**❓ " + next_page_question(data["next_page"]) + "**")
    if data.get("web_url"):
        lines.append(f"🔗 [دیدن در سینماتیکت]({data['web_url']})")
    return lines


def render(data: Any) -> str | None:
    """The markdown for a list answer, or None when the answer has no list."""
    if not isinstance(data, dict):
        return None
    key = next((name for name in _SECTIONS if name in data and isinstance(data[name], list)), None)
    if key is None:
        return None
    blocks: list[list[str]] = []
    if data.get("title"):
        blocks.append([f"**{data['title']}**"])
    items = data[key]
    if not items:
        blocks.append(["نتیجه‌ای پیدا نشد."])
    elif key == "sessions":
        blocks.append([sessions_table(items, with_movie=bool(data.get("with_movie")))])
    else:
        blocks.append([_SECTIONS[key](items)])
    blocks.append(_footer(data))
    blocks.append([SIGNATURE])
    return "\n\n".join("\n".join(block) for block in blocks if block)
