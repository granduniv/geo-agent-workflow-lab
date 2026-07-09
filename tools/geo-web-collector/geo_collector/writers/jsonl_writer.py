from __future__ import annotations

import json
from pathlib import Path

from geo_collector.models import CollectedResult


class JsonlWriter:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, result: CollectedResult) -> None:
        with self.path.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(result.to_jsonable(), ensure_ascii=False) + "\n")
