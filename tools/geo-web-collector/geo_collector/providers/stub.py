from __future__ import annotations

from geo_collector.core.time import now_local
from geo_collector.extractors.link_extractor import extract_links_from_text, format_reference_links
from geo_collector.models import CollectedResult
from geo_collector.providers.base import WebProvider


class StubProvider(WebProvider):
    provider_id = "stub"
    app_name = "Stub"
    start_url = "about:blank"

    async def open(self) -> None:
        pass

    async def ensure_logged_in(self) -> None:
        pass

    async def new_chat(self) -> None:
        pass

    async def set_model(self, model: str | None) -> str:
        return model or "默认"

    async def set_network_mode(self, network_mode: str) -> str:
        if network_mode in {"default", "默认", ""}:
            return "默认"
        if network_mode in {"search", "联网", "开启联网", "已开启联网/搜索"}:
            return "已开启联网/搜索"
        return "不确定"

    async def ask(self, question: str, *, job_id: str, artifact_dir: str) -> CollectedResult:
        answer = (
            f"这是 stub provider 的占位回答，用于验证采集链路。问题：{question}\n\n"
            "参考：[OpenAI](https://openai.com) 和 https://example.com/source。"
        )
        links = extract_links_from_text(answer)
        return CollectedResult(
            job_id=job_id,
            question_time=now_local(),
            app_name=self.app_name,
            provider=self.provider_id,
            model="默认",
            network_mode="默认",
            account_status="已登录",
            question=question,
            answer=answer,
            reference_links=links,
            reference_links_text=format_reference_links(links),
            status="success",
            artifact_dir=artifact_dir,
            copied_markdown=answer,
        )

    async def close(self) -> None:
        pass
