from __future__ import annotations

from typing import Any


ASSISTANT_SELECTORS = [
    ".md-box-root",
    '[data-copy-telemetry="right_click_copy"]',
    '[data-render-engine="node"][data-plugin-identifier*="block_type:10000"]',
    '[data-testid*="message"]',
    '[class*="assistant"]',
    '[class*="answer"]',
    '[class*="message"]',
    "article",
]

INPUT_SELECTORS = [
    'textarea',
    '[contenteditable="true"]',
    '[role="textbox"]',
]

SEND_SELECTORS = [
    ".send-btn-wrapper button",
    'button:has(svg[class*="send-msg-btn"])',
    'button:has-text("发送")',
    'button:has-text("Send")',
    '[aria-label*="发送"]',
    '[aria-label*="Send"]',
]

NEW_CHAT_SELECTORS = [
    'button:has-text("新对话")',
    'button:has-text("新建对话")',
    'a:has-text("新对话")',
    'a:has-text("新建对话")',
    '[aria-label*="新对话"]',
    '[aria-label*="新建"]',
]

COPY_SELECTORS = [
    'button:has-text("复制")',
    '[aria-label*="复制"]',
    '[data-testid*="copy"]',
]


async def first_visible(page: Any, selectors: list[str], timeout: int = 1500) -> Any | None:
    for selector in selectors:
        try:
            locator = page.locator(selector)
            count = await locator.count()
            for index in range(count - 1, -1, -1):
                candidate = locator.nth(index)
                if await candidate.is_visible(timeout=timeout):
                    return candidate
        except Exception:
            continue
    return None


async def last_assistant_locator(page: Any) -> Any:
    for selector in ASSISTANT_SELECTORS:
        locator = page.locator(selector)
        try:
            await locator.last.wait_for(state="visible", timeout=5000)
            if await locator.count() > 0:
                return locator.last
        except Exception:
            continue
    return page.locator("body")


async def click_last_copy_button(page: Any) -> bool:
    for selector in COPY_SELECTORS:
        locator = page.locator(selector)
        try:
            count = await locator.count()
            if count:
                await locator.nth(count - 1).click(timeout=1200)
                return True
        except Exception:
            continue
    return False
