"""Server status."""

import os
import time
from typing import Any

from .. import __version__
from ..registry import tool
from ..services import core
from ..services.http import api
from ..services.result import Err, Ok

EXAMPLES = [
    "فیلم‌های در حال اکران در تهران را با امتیازشان نشان بده",
    "برای فیلم «حاشیه» امشب در مشهد سانس خالی پیدا کن و لینک رزرو بده",
    "نقاط قوت و ضعف فیلم انیمیشن سفینه نجات از نظر مخاطبان چیست؟",
]
NEXT_STEP = (
    "Tell the user in Persian that Cinematicket works (version, latency), then offer these example requests "
    "so they can ask right away."
)


@tool("Server status")
async def ct_status() -> dict[str, Any]:
    """Is cinematicket.org reachable and how fast: version, a live latency check and what is cached.

    Call when other tools fail: tells a blocked network from a bad argument.
    """
    started_at = time.monotonic()
    match await api("cinematicket/config"):
        case Ok():
            reach: dict[str, Any] = {"ok": True, "latency_ms": round((time.monotonic() - started_at) * 1000)}
        case Err(message):
            reach = {"ok": False, "error": message}
    hint: dict[str, Any] = {"suggest_to_user": EXAMPLES, "instruction": NEXT_STEP} if reach["ok"] else {}
    return {
        **hint,
        "version": __version__,
        "cinematicket": reach,
        "proxy": bool(os.environ.get("CINEMATICKET_MCP_PROXY")),
        "cached": sorted(key.split(":")[0] for key in core._CACHE),
    }
