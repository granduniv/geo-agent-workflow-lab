from __future__ import annotations

import atexit
from typing import Any

from geo_collector.config import Settings
from geo_collector.providers.base import WebProvider


class PlaywrightWebProvider(WebProvider):
    provider_id = "base"
    app_name = "Base"
    start_url = "about:blank"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.playwright: Any = None
        self.context: Any = None
        self.page: Any = None
        self._lock_path = self.settings.profiles_dir / self.provider_id / ".lock"

    async def start_browser(self) -> None:
        from playwright.async_api import async_playwright

        self._acquire_lock()
        self.playwright = await async_playwright().start()
        user_data_dir = self.settings.profiles_dir / self.provider_id
        user_data_dir.mkdir(parents=True, exist_ok=True)
        self.context = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            headless=False,
            viewport={"width": 1440, "height": 1000},
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
        )
        await self.context.grant_permissions(["clipboard-read", "clipboard-write"])
        self.page = self.context.pages[0] if self.context.pages else await self.context.new_page()
        await self.page.goto(self.start_url, wait_until="domcontentloaded")

    async def open(self) -> None:
        await self.start_browser()

    async def close(self) -> None:
        if self.context:
            await self.context.close()
        if self.playwright:
            await self.playwright.stop()
        self._release_lock()

    def _acquire_lock(self) -> None:
        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        if self._lock_path.exists():
            raise RuntimeError(f"profile 正在被占用：{self._lock_path}")
        self._lock_path.write_text("locked", encoding="utf-8")
        atexit.register(self._release_lock)

    def _release_lock(self) -> None:
        try:
            self._lock_path.unlink()
        except FileNotFoundError:
            pass
