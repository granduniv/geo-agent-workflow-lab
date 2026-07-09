from __future__ import annotations

import json
from pathlib import Path

from geo_collector.config import Settings
from geo_collector.models import CollectedResult, ReferenceLink


class ArtifactStore:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def job_dir(self, provider: str, job_id: str) -> Path:
        short_id = job_id.split("-")[0]
        return self.settings.runs_dir / provider / f"job_{short_id}"

    def prepare_job_dir(self, provider: str, job_id: str) -> Path:
        path = self.job_dir(provider, job_id)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def write_input(self, artifact_dir: Path, payload: dict) -> None:
        self._write_json(artifact_dir / "input.json", payload)

    def write_result(self, result: CollectedResult) -> None:
        artifact_dir = Path(result.artifact_dir)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        self._write_json(artifact_dir / "result.json", result.to_jsonable())
        (artifact_dir / "answer.txt").write_text(result.answer, encoding="utf-8")
        (artifact_dir / "references.txt").write_text(result.reference_links_text, encoding="utf-8")
        self._write_references(artifact_dir / "references.json", result.reference_links)
        if result.copied_markdown:
            (artifact_dir / "copied.md").write_text(result.copied_markdown, encoding="utf-8")
        for name in ("final.html", "network.jsonl", "error.txt"):
            target = artifact_dir / name
            if not target.exists():
                target.write_text("", encoding="utf-8")

    def write_error(self, artifact_dir: Path, message: str) -> None:
        artifact_dir.mkdir(parents=True, exist_ok=True)
        (artifact_dir / "error.txt").write_text(message, encoding="utf-8")

    @staticmethod
    def _write_json(path: Path, payload: dict) -> None:
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )

    @staticmethod
    def _write_references(path: Path, links: list[ReferenceLink]) -> None:
        payload = [link.model_dump(mode="json") for link in links]
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
