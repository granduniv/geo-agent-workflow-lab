from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo


DEFAULT_TZ = ZoneInfo("Asia/Shanghai")


def now_local() -> datetime:
    return datetime.now(DEFAULT_TZ)


def now_iso() -> str:
    return now_local().isoformat()


def feishu_datetime(value: datetime) -> str:
    return value.astimezone(DEFAULT_TZ).strftime("%Y-%m-%d %H:%M:%S")
