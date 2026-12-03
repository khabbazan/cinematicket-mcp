"""Persian display formats: digits, Toman amounts, clock times and the next-page question."""

_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_UNITS = ((1_000_000_000, "میلیارد"), (1_000_000, "میلیون"), (1_000, "هزار"))


def persian_digits(text: object) -> str:
    """The text with Latin digits replaced by Persian ones."""
    return str(text).translate(_PERSIAN_DIGITS)


def rial_to_toman(rial: int | float | None) -> int | None:
    """The site's API prices are in Rial (the page shows Toman = Rial / 10)."""
    return None if rial is None else round(rial / 10)


def _number(value: float) -> str:
    """Up to two decimals without trailing zeros, with Persian digits and separators."""
    text = f"{value:,.2f}".rstrip("0").rstrip(".")
    return persian_digits(text).replace(",", "٬").replace(".", "٫")


def format_toman(amount: int | float | None) -> str:
    """A Toman amount: 180000 -> «۱۸۰٬۰۰۰», shown in full because ticket prices are small numbers."""
    if amount is None:
        return "—"
    if amount >= 1_000_000_000:
        return f"{_number(amount / 1_000_000_000)} {_UNITS[0][1]}"
    return persian_digits(f"{round(amount):,}").replace(",", "٬")


def price_range(low: int | None, high: int | None) -> str:
    """«۱۸۰٬۰۰۰» or «۱۸۰٬۰۰۰ تا ۲۵۰٬۰۰۰» for Toman prices; «—» when unknown."""
    if low is None and high is None:
        return "—"
    if high is None or low == high:
        return format_toman(low)
    return f"{format_toman(low)} تا {format_toman(high)}"


def clock(iso: str) -> str:
    """'2026-12-03T18:30:00+03:30' -> «۱۸:۳۰»."""
    return persian_digits(iso[11:16])


def next_page_question(next_page: int, argument: str = "page") -> str:
    """The question to put to the user under a list, with the call that answers a yes."""
    return f"آیا صفحه بعدی را نشان بدهم؟ (از کاربر بپرس و منتظر پاسخ بمان؛ اگر بله گفت، همین فراخوانی را با `{argument}={next_page}` تکرار کن.)"
