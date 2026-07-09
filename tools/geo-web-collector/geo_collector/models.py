from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReferenceLink(BaseModel):
    title: str | None = None
    raw_url: str
    url: str
    snippet: str | None = None


class CollectedResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: str
    question_time: datetime
    app_name: str
    provider: str
    model: str = "默认"
    network_mode: str = "默认"
    account_status: str = "不确定"
    question: str
    answer: str
    reference_links: list[ReferenceLink] = Field(default_factory=list)
    reference_links_text: str = "无明确参考来源链接"
    reference_source: str = "unknown"
    conversation_id: str | None = None
    answer_message_id: str | None = None
    status: str = "success"
    error_message: str = ""
    artifact_dir: str = ""
    copied_markdown: str = ""
    search_keywords: list[str] | None = None
    search_keywords_count: int | None = None
    suggested_questions: list[str] | None = None
    screenshot_evidence_url: str = ""

    def to_jsonable(self) -> dict[str, Any]:
        data = self.model_dump(mode="json")
        data["question_time"] = self.question_time.isoformat()
        return data


class JobRecord(BaseModel):
    id: str
    question: str
    provider: str
    app_name: str
    model: str
    network_mode: str
    question_id: str = ""
    channel: str = ""
    sample_round: int = 1
    batch_id: str = "default"
    status: str
    retry_count: int = 0
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    error_message: str | None = None
    artifact_dir: str | None = None


class QuestionRow(BaseModel):
    question: str
    providers: list[str]
    model: str = "默认"
    network_mode: str = "默认"
    question_id: str = ""
    sample_round: int = 1
    batch_id: str = "default"


class ProviderPaused(Exception):
    def __init__(self, status: str, message: str) -> None:
        super().__init__(message)
        self.status = status
