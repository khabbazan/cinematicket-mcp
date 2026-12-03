"""The category shelves as JSON."""

import json

from ..tools.categories import category_list


async def read() -> str:
    """The movie categories (id and name)."""
    shelves = (await category_list()).unwrap()
    return json.dumps([{"id": s["id"], "name": s["name"]} for s in shelves], ensure_ascii=False)
