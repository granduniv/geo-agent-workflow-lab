from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any


class NetworkRecorder:
    def __init__(self, path: Path, capture_patterns: list[str] | None = None) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.capture_patterns = capture_patterns or []
        self._cdp: Any = None
        # requestId -> url，仅记录命中 capture_patterns 的请求
        self._matched: dict[str, str] = {}

    async def attach(self, page: Any) -> None:
        async def on_response(response: Any) -> None:
            payload = {
                "url": response.url,
                "status": response.status,
                "request_method": response.request.method,
            }
            with self.path.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(payload, ensure_ascii=False) + "\n")

        page.on("response", on_response)

        if not self.capture_patterns:
            return

        # 用 CDP 拿原始响应字节：Playwright 的 response.text()/body() 会在流式响应
        # 的分块边界处把 UTF-8 中文解坏，CDP 的 getResponseBody 返回未经解码的原始体。
        try:
            self._cdp = await page.context.new_cdp_session(page)
            await self._cdp.send("Network.enable")

            def on_response_received(event: dict) -> None:
                url = event.get("response", {}).get("url", "")
                if any(p in url for p in self.capture_patterns):
                    self._matched[event["requestId"]] = url

            self._cdp.on("Network.responseReceived", on_response_received)
        except Exception:
            self._cdp = None

    async def dump_matched_bodies(self, target_dir: Path) -> list[Path]:
        """回答结束后调用：把命中 capture_patterns 的响应体（原始字节）落盘。"""
        if not self._cdp or not self._matched:
            return []
        target_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for idx, (request_id, url) in enumerate(self._matched.items()):
            try:
                result = await self._cdp.send(
                    "Network.getResponseBody", {"requestId": request_id}
                )
            except Exception as exc:  # body 已被丢弃 / 请求未完成等
                (target_dir / f"{idx}.error.txt").write_text(
                    f"{url}\n{exc}", encoding="utf-8"
                )
                continue
            body = result.get("body", "")
            out = target_dir / f"{idx}.txt"
            if result.get("base64Encoded"):
                out.write_bytes(base64.b64decode(body))
            else:
                out.write_text(body, encoding="utf-8")
            written.append(out)
        return written
