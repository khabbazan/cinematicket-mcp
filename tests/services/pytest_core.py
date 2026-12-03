"""This module provides tests for the shared helpers: folding, the availability rule, booking links, formats.

The following test cases are included:
    - test_success_fold_unifies_arabic_and_persian_letters_and_digits
    - test_success_strip_html_keeps_the_text
    - test_success_session_status_covers_the_four_states
    - test_success_booking_url_adds_festival_suffix
    - test_success_prices_are_converted_from_rial_to_toman
    - test_success_jalali_dates
    - test_failed_http_refuses_paths_outside_the_allow_list
    - test_failed_image_refuses_other_hosts
"""

from cinematicket_mcp.services import core, http
from cinematicket_mcp.services.format import clock, format_toman, price_range, rial_to_toman
from cinematicket_mcp.services.result import Err
from cinematicket_mcp.services.table import jalali

from tests.factory import FROZEN_NOW


def test_success_fold_unifies_arabic_and_persian_letters_and_digits() -> None:
    """"""
    assert core.fold("خانوادگي") == core.fold("خانوادگی")
    assert core.fold("۱۴۰۵") == "1405"


def test_success_strip_html_keeps_the_text() -> None:
    """"""
    assert core.strip_html("<p>سلام&nbsp;دنیا</p><p>خط دوم<br>سوم</p>") == "سلام دنیا\nخط دوم\nسوم"


def test_success_session_status_covers_the_four_states() -> None:
    """"""
    base = {
        "id": 1,
        "start_at": "2026-12-03T21:00:00+03:30",
        "remaining_capacity": None,
        "badge": "",
        "can_order": True,
    }
    assert core.session_status(base, FROZEN_NOW) == "bookable"
    assert core.session_status({**base, "remaining_capacity": 0}, FROZEN_NOW) == "sold_out"
    assert core.session_status({**base, "badge": "تکمیل ظرفیت"}, FROZEN_NOW) == "sold_out"
    assert core.session_status({**base, "sale_start_at": "2026-12-03T20:00:00+03:30"}, FROZEN_NOW) == "not_on_sale"
    assert core.session_status({**base, "start_at": "2026-12-03T17:00:00+03:30"}, FROZEN_NOW) == "past"


def test_success_booking_url_adds_festival_suffix() -> None:
    """"""
    plain = {"id": 7, "driver": "samfa", "festival_id": None}
    assert core.booking_url(plain) == "https://cinematicket.org/ticket/choose-seat/init/samfa/7"
    assert core.booking_url({**plain, "festival_id": 3}).endswith("/init/samfa/7/festival")


def test_success_prices_are_converted_from_rial_to_toman() -> None:
    """The site's API says 1,800,000 where its page shows 180,000 Toman."""
    assert rial_to_toman(1_800_000) == 180_000
    assert format_toman(180_000) == "۱۸۰٬۰۰۰"
    assert price_range(90_000, 180_000) == "۹۰٬۰۰۰ تا ۱۸۰٬۰۰۰"
    assert price_range(None, None) == "—"
    assert clock("2026-12-03T18:30:00+03:30") == "۱۸:۳۰"


def test_success_jalali_dates() -> None:
    """"""
    assert jalali("2026-12-03") == "پنجشنبه ۱۲ آذر"
    assert jalali("2026-03-21") == "شنبه ۱ فروردین"


async def test_failed_http_refuses_paths_outside_the_allow_list(fake_api) -> None:
    """Payment, login and seat-selection endpoints are never called, whatever the argument."""
    for path in ("payment/baskets/", "users/login/otp", "cinematicket/select-seat/1", "v2/sessions/1/plan", "../x"):
        assert isinstance(await http.api(path), Err)
    assert fake_api.calls == []


async def test_failed_image_refuses_other_hosts(fake_api) -> None:
    """"""
    for url in ("https://evil.example/a.jpg", "http://static.cdn.asset.cinematicket.org/a.jpg"):
        assert isinstance(await http.image(url), Err)
    assert fake_api.calls == []


async def test_success_resolve_city_by_name_or_id(site) -> None:
    """"""
    for name in ("تهران", "Theran", "235"):
        assert (await core.resolve_city(name)).unwrap()["id"] == 235


async def test_failed_resolve_city_unknown_name(site) -> None:
    """"""
    assert isinstance(await core.resolve_city("آتلانتیس"), Err)
