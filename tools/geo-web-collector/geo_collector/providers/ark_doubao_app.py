from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from geo_collector.config import Settings
from geo_collector.core.time import now_local
from geo_collector.extractors.link_extractor import format_reference_links
from geo_collector.models import CollectedResult, ReferenceLink
from geo_collector.providers.base import WebProvider


class ArkDoubaoAppProvider(WebProvider):
    provider_id = "ark_doubao_app"
    app_name = "豆包"
    start_url = "https://ark.cn-beijing.volces.com/api/v3/responses"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model = settings.ark_doubao_app_model

    async def open(self) -> None:
        pass

    async def ensure_logged_in(self) -> None:
        if not self.settings.ark_api_key:
            raise RuntimeError("缺少环境变量 ARK_API_KEY")

    async def new_chat(self) -> None:
        pass

    async def set_model(self, model: str | None) -> str:
        if model and model not in {"默认", "其他"}:
            self._model = model
        return self._model

    async def set_network_mode(self, network_mode: str) -> str:
        return "已开启联网/搜索"

    async def ask(self, question: str, *, job_id: str, artifact_dir: str) -> CollectedResult:
        artifact_path = Path(artifact_dir)
        artifact_path.mkdir(parents=True, exist_ok=True)
        payload = self._build_payload(question)
        (artifact_path / "ark_request.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        status, raw_text = await asyncio.to_thread(self._post_json, payload)
        (artifact_path / "raw_response.json").write_text(raw_text, encoding="utf-8")
        if status < 200 or status >= 300:
            (artifact_path / "ark_error.txt").write_text(raw_text, encoding="utf-8")
            raise RuntimeError(f"Ark Responses API 返回 HTTP {status}")
        try:
            raw = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Ark Responses API 返回非 JSON") from exc

        parsed = parse_ark_doubao_app_response(raw)
        (artifact_path / "ark_parsed.json").write_text(
            json.dumps(parsed["artifact"], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        answer = parsed["answer"].strip()
        if not answer:
            raise RuntimeError("Ark Responses API 未返回有效答案文本")

        return CollectedResult(
            job_id=job_id,
            question_time=now_local(),
            app_name=self.app_name,
            provider=self.provider_id,
            model=self._model,
            network_mode="已开启联网/搜索",
            account_status="不确定",
            question=question,
            answer=answer,
            reference_links=parsed["reference_links"],
            reference_links_text=parsed["reference_links_text"],
            reference_source="ark_doubao_app.ai_search",
            status="success",
            artifact_dir=artifact_dir,
            copied_markdown=answer,
            search_keywords=parsed["queries"],
            search_keywords_count=len(parsed["queries"]),
        )

    async def close(self) -> None:
        pass

    def _build_user_location(self) -> dict[str, str] | None:
        """联网搜索定位（决策 D54）：从 Settings（.env）读取；三项全空则不传。"""
        location = {
            "country": self.settings.ark_user_location_country.strip(),
            "region": self.settings.ark_user_location_region.strip(),
            "city": self.settings.ark_user_location_city.strip(),
        }
        location = {key: value for key, value in location.items() if value}
        if not location:
            return None
        return {"type": "approximate", **location}

    def _build_payload(self, question: str) -> dict[str, Any]:
        # user_location 必须放在 doubao_app 工具顶层（放进 ai_search feature 会被 API 400 拒绝）
        tool: dict[str, Any] = {
            "type": "doubao_app",
            "feature": {
                "ai_search": {"type": "enabled"},
            },
        }
        user_location = self._build_user_location()
        if user_location:
            tool["user_location"] = user_location
        return {
            "model": self._model,
            "stream": False,
            "tools": [tool],
            "input": [
                {
                    "role": "user",
                    "content": [{"type": "input_text", "text": question}],
                }
            ],
        }

    def _post_json(self, payload: dict[str, Any]) -> tuple[int, str]:
        url = self.settings.ark_base_url.rstrip("/") + "/responses"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.settings.ark_api_key}",
                "Content-Type": "application/json",
                "ark-beta-doubao-app": "true",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return response.status, response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8", errors="replace")


def parse_ark_doubao_app_response(raw: dict[str, Any]) -> dict[str, Any]:
    output = raw.get("output") if isinstance(raw.get("output"), list) else []
    answer_parts: list[str] = []
    queries: list[str] = []
    reference_links: list[ReferenceLink] = []
    search_summary = ""
    tool_usage = _tool_usage(raw)

    for item in output:
        if not isinstance(item, dict):
            continue
        blocks = item.get("blocks") if isinstance(item.get("blocks"), list) else []
        for block in blocks:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "output_text" and isinstance(block.get("text"), str):
                answer_parts.append(block["text"])
            if block.get("type") == "search":
                search_summary = str(block.get("summary") or search_summary)
                queries.extend(_string_list(block.get("queries")))
                reference_links.extend(_links_from_results(block.get("results")))

        content = item.get("content") if isinstance(item.get("content"), list) else []
        for block in content:
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                answer_parts.append(block["text"])

    reference_links_text = format_reference_links(
        reference_links,
        (search_summary, len(reference_links)) if search_summary else None,
    )
    return {
        "answer": "\n\n".join(part for part in answer_parts if part.strip()),
        "queries": queries,
        "reference_links": reference_links,
        "reference_links_text": reference_links_text,
        "artifact": {
            "tool_usage": tool_usage,
            "search_summary": search_summary,
            "queries": queries,
            "reference_links": [link.model_dump(mode="json") for link in reference_links],
        },
    }


def _links_from_results(results: Any) -> list[ReferenceLink]:
    if not isinstance(results, list):
        return []
    links: list[ReferenceLink] = []
    seen: set[str] = set()
    for item in results:
        if not isinstance(item, dict):
            continue
        card = item.get("text_card") if isinstance(item.get("text_card"), dict) else item
        url = str(card.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        title = str(card.get("title") or "").strip() or None
        site = str(card.get("sitename") or "").strip()
        links.append(ReferenceLink(title=title, raw_url=url, url=url, snippet=site or None))
    return links


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _tool_usage(raw: dict[str, Any]) -> dict[str, Any]:
    usage = raw.get("usage") if isinstance(raw.get("usage"), dict) else {}
    details = usage.get("tool_usage_details") or usage.get("ToolUsageDetails") or {}
    return details if isinstance(details, dict) else {}
