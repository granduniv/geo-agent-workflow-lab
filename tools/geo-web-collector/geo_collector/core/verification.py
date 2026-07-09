from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


VERIFICATION_TEXT_PATTERNS = (
    "验证",
    "安全校验",
    "拖动",
    "滑块",
    "请选择",
    "完成验证",
    "图片",
    "验证码",
)


async def wait_for_manual_verification_if_present(
    page: Any,
    artifact_dir: Path,
    *,
    timeout_seconds: int = 900,
) -> bool:
    if not await _verification_visible(page):
        return False

    log_path = artifact_dir / "verification_events.jsonl"
    _append_event(log_path, {"event": "detected"})
    try:
        await page.bring_to_front()
    except Exception:
        pass

    start = datetime.now().timestamp()
    while datetime.now().timestamp() - start < timeout_seconds:
        if not await _verification_visible(page):
            _append_event(log_path, {"event": "resolved"})
            return True
        await page.wait_for_timeout(2000)

    _append_event(log_path, {"event": "timeout"})
    raise TimeoutError("检测到人机校验，但等待手动完成超时")


async def _verification_visible(page: Any) -> bool:
    try:
        text = await page.locator("body").inner_text(timeout=1000)
    except Exception:
        text = ""
    if any(pattern in text for pattern in VERIFICATION_TEXT_PATTERNS):
        try:
            input_count = await page.locator("textarea, [contenteditable='true'], [role='textbox']").count()
            if input_count:
                return False
        except Exception:
            pass
        return True

    selectors = [
        "iframe[src*='captcha']",
        "iframe[src*='verify']",
        "[class*='captcha']",
        "[class*='verify']",
        "[class*='security']",
    ]
    for selector in selectors:
        try:
            if await page.locator(selector).first.is_visible(timeout=300):
                return True
        except Exception:
            continue
    return False


def count_verification_events(runs_dir: Path, provider: str | None = None) -> int:
    pattern = f"{provider}/job_*/verification_events.jsonl" if provider else "*/job_*/verification_events.jsonl"
    total = 0
    for path in runs_dir.glob(pattern):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("event") == "detected":
                total += 1
    return total


def record_verification_event(artifact_dir: Path, event: str, **extra: Any) -> None:
    _append_event(artifact_dir / "verification_events.jsonl", {"event": event, **extra})


def _append_event(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {"time": datetime.now().isoformat(timespec="seconds"), **payload}
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(event, ensure_ascii=False) + "\n")
