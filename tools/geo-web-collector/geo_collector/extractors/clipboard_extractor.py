from __future__ import annotations

from typing import Any


async def read_clipboard(page: Any) -> str:
    await page.bring_to_front()
    value = await page.evaluate("navigator.clipboard.readText()")
    return value or ""
