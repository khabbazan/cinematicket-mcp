"""The follow-up offers that end an answer. Each answer gets only the offers that make sense for what it shows
(a single film, no showing film, no city, sold-out sessions...), never one fixed list everywhere."""

from typing import Any

RULE = (
    "حتماً همه‌ی این بولت‌ها را عیناً و به‌صورت بولت‌پوینت در پایان پاسخ به کاربر نشان بده "
    "(حذف یا خلاصه‌شان نکن، چیز دیگری هم به آن‌ها اضافه نکن) و بپرس کدام را می‌خواهد:"
)


def films(cards: list[dict[str, Any]], *, city: bool, only_available: bool) -> list[str]:
    """After a list of films, plays or concerts."""
    if not cards:
        return []
    one = len(cards) == 1
    this = "این فیلم" if one else "یکی از این فیلم‌ها"
    pick = "" if one else " (اسم فیلم رو بگو)"
    showing = [card for card in cards if card.get("showing")]
    offers = [f"می‌خوای خلاصه‌ای از نظرات کاربرانی که {this} رو دیدن (نقاط قوت و ضعفش) بهت بگم؟{pick}"]
    if showing:
        where = "" if city else " (شهرت رو هم بگو تا فقط سانس‌های همون شهر رو بیارم)"
        offers.append(f"می‌خوای سانس‌های خالی {this} رو در سینماها، با لینک رزرو، برات بگم؟{where}")
    offers.append(f"می‌خوای اطلاعات کامل {this} (داستان، بازیگران، کارگردان، تریلر) رو بگم؟{pick}")
    if not showing and any(card.get("showing") is False for card in cards) and not only_available:
        offers.append("هیچ‌کدوم الان اکران ندارن؛ می‌خوای فقط فیلم‌های در حال اکران رو ببینی؟")
    elif showing and len(showing) < len(cards) and not only_available:
        offers.append("می‌خوای فقط فیلم‌هایی که الان اکران دارن رو نشون بدم؟")
    return offers


def cinemas(cards: list[dict[str, Any]], *, city: bool, only_showing: bool) -> list[str]:
    """After a list of cinemas."""
    if not cards:
        return []
    one = len(cards) == 1
    this = "این سینما" if one else "یکی از این سینماها"
    pick = "" if one else " (اسم سینما رو بگو)"
    open_ones = [card for card in cards if card.get("films_showing") != 0]
    offers = []
    if open_ones:
        offers.append(f"می‌خوای فیلم‌ها و سانس‌های خالی {this} رو، با لینک رزرو، برات بگم؟{pick}")
    offers.append(f"می‌خوای خلاصه‌ای از نظرات تماشاگرهایی که به {this} رفتن بهت بگم؟{pick}")
    if not only_showing and any(card.get("films_showing") == 0 for card in cards) and len(cards) > 1:
        offers.append("می‌خوای فقط سینماهایی رو ببینی که الان فیلم در حال اکران دارن؟")
    if not city:
        offers.append("می‌خوای فقط سینماهای یه شهر مشخص رو ببینی؟ (اسم شهر رو بگو)")
    return offers


def sessions(rows: list[dict[str, Any]], *, subject: str, city: bool, only_available: bool, cinema: bool) -> list[str]:
    """After a table of showtimes of one film (`subject` is its name) or of one cinema (`cinema`)."""
    if not rows:
        return ["سانسی پیدا نشد؛ می‌خوای روز، ساعت یا قیمت دیگه‌ای رو امتحان کنم؟"] + (
            [] if city or cinema else ["می‌خوای شهر دیگه‌ای رو چک کنم؟ (اسم شهر رو بگو)"]
        )
    offers = [
        "می‌خوای خلاصه‌ای از نظرات تماشاگرهایی که به این سینما رفتن بهت بگم؟"
        if cinema
        else f"می‌خوای خلاصه‌ای از نظرات کاربرانی که «{subject}» رو دیدن (نقاط قوت و ضعفش) بهت بگم؟",
        "می‌خوای سانس‌ها رو به یه روز، ساعت یا قیمت مشخص محدود کنم؟"
        if len(rows) > 3
        else "می‌خوای روز، ساعت یا قیمت دیگه‌ای رو هم چک کنم؟",
    ]
    if not city and not cinema:
        offers.append("می‌خوای فقط سانس‌های یه شهر مشخص رو ببینی؟ (اسم شهر رو بگو)")
    if not only_available and any(row.get("status") != "bookable" for row in rows):
        offers.append("می‌خوای فقط سانس‌های قابل رزرو رو نشون بدم؟")
    return offers


def movie(*, city: bool, has_sessions: bool) -> list[str]:
    """After the details of one film."""
    offers = ["می‌خوای خلاصه‌ای از نظرات کاربرانی که این فیلم رو دیدن (نقاط قوت و ضعفش) بهت بگم؟"]
    if has_sessions:
        offers.append("می‌خوای سانس‌های خالی این فیلم رو، با لینک رزرو، برات بگم؟")
    elif not city:
        offers.append("می‌خوای ببینم این فیلم در شهر تو اکران داره یا نه؟ (اسم شهر رو بگو)")
    else:
        offers.append("این فیلم الان در این شهر سانسی نداره؛ می‌خوای شهر دیگه‌ای رو چک کنم؟")
    return offers


def box_office(cards: list[dict[str, Any]]) -> list[str]:
    """After the all-time box office table: the answer is the top list, so it does not offer more pages."""
    if not cards:
        return []
    return [
        "می‌خوای اطلاعات کامل یکی از این فیلم‌ها (داستان، بازیگران، کارگردان) رو بگم؟ (اسم فیلم رو بگو)",
        "می‌خوای خلاصه‌ای از نظرات مخاطب‌های یکی از این فیلم‌ها رو بگم؟ (اسم فیلم رو بگو)",
        "می‌خوای ببینی کدوم‌ها الان در شهر تو اکران دارن؟ (اسم شهر رو بگو)",
    ]
