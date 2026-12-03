"""How tool results are sent: a Persian table for a list, otherwise one compact JSON block; posters ride along as images."""

import asyncio
import functools
import json
from typing import Any

from mcp.server.mcpserver.utilities.types import Image

from .http import image
from .result import Ok
from .table import SIGNATURE, render

MAX_POSTERS = 10


def _slim(data: Any) -> Any:
    """Drop None / empty values recursively so JSON answers stay short."""
    if isinstance(data, dict):
        return {key: _slim(value) for key, value in data.items() if value not in (None, "", [], {})}
    if isinstance(data, list):
        return [_slim(value) for value in data]
    return data


async def _posters(urls: list[str]) -> list[Image]:
    """Download up to MAX_POSTERS posters (CDN host only); a failed poster is skipped, never an error."""
    results = await asyncio.gather(*(image(url) for url in urls[:MAX_POSTERS]))
    return [
        Image(data=result.value[0], format=result.value[1].split("/")[-1])
        for result in results
        if isinstance(result, Ok)
    ]


def compact(function):
    """Return the tool result as a markdown table when it lists items, else as one compact JSON text block.

    A result may carry `posters` (image URLs to attach as image content); they are removed from the text."""

    @functools.wraps(function)
    async def run(*arguments, **keyword_arguments):
        """"""
        data = await function(*arguments, **keyword_arguments)
        posters = data.pop("posters", None) if isinstance(data, dict) else None
        if isinstance(data, dict):
            data["notice"] = SIGNATURE
        text = render(data) or json.dumps(_slim(data), ensure_ascii=False, separators=(",", ":"))
        images = await _posters(posters) if posters else []
        return [text, *images] if images else text

    return run
