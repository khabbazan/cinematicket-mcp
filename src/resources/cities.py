"""The cities as JSON."""

import json

from ..services import core


async def read() -> str:
    """The cities with ids."""
    rows = (await core.cities()).unwrap()
    return json.dumps(
        [
            {"id": r["id"], "name": r["name_fa"], "name_en": r["name_en"], "province": r["province"]["name_fa"]}
            for r in rows
        ],
        ensure_ascii=False,
    )
