"""How tool results are sent: a Persian table for a list, otherwise one compact JSON block."""

import functools
import json
from typing import Any

from .table import SIGNATURE, render


def _slim(data: Any) -> Any:
    """Drop None / empty values recursively so JSON answers stay short."""
    if isinstance(data, dict):
        return {key: _slim(value) for key, value in data.items() if value not in (None, "", [], {})}
    if isinstance(data, list):
        return [_slim(value) for value in data]
    return data


def compact(function):
    """Return the tool result as a markdown table when it lists items, else as one compact JSON text block."""

    @functools.wraps(function)
    async def run(*arguments, **keyword_arguments):
        """"""
        data = await function(*arguments, **keyword_arguments)
        if isinstance(data, dict):
            data["notice"] = SIGNATURE
        text = render(data) or json.dumps(_slim(data), ensure_ascii=False, separators=(",", ":"))
        return text

    return run
