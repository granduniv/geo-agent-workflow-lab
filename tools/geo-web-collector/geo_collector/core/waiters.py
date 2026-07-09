from __future__ import annotations

import time
from typing import Any


async def wait_until_answer_finished(
    page: Any,
    message_locator: Any,
    *,
    total_timeout: int = 180,
    short_answer_window: int = 6,
    interval_ms: int = 1500,
) -> str:
    start = time.monotonic()
    last_text = ""
    last_changed = time.monotonic()

    while time.monotonic() - start < total_timeout:
        current_text = await _safe_inner_text(message_locator)
        if current_text != last_text:
            last_text = current_text
            last_changed = time.monotonic()

        stop_visible = await _any_visible(page, ["text=停止生成", "text=停止", "text=Stop"])
        stable_seconds = time.monotonic() - last_changed

        if last_text and not stop_visible and stable_seconds >= short_answer_window:
            return last_text

        await page.wait_for_timeout(interval_ms)

    raise TimeoutError(f"回答生成等待超过 {total_timeout} 秒")


async def _safe_inner_text(locator: Any) -> str:
    try:
        return (await locator.inner_text()).strip()
    except Exception:
        return ""


async def _any_visible(page: Any, selectors: list[str]) -> bool:
    for selector in selectors:
        try:
            if await page.locator(selector).last.is_visible(timeout=300):
                return True
        except Exception:
            continue
    return False
