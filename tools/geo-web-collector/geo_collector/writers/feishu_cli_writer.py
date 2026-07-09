from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from typing import Any

from geo_collector.config import Settings
from geo_collector.core.time import feishu_datetime
from geo_collector.models import CollectedResult


ANSWER_LIMIT = 50000


PROVIDER_TO_FEISHU = {
    "ark_doubao_app": "豆包",
    "doubao": "豆包",
    "qwen": "通义千问",
    "yuanbao": "腾讯元宝",
    "deepseek": "DeepSeek",
    "kimi": "Kimi",
    "stub": "豆包",
}

FEISHU_TO_PROVIDER = {
    value: key
    for key, value in PROVIDER_TO_FEISHU.items()
    if key not in {"stub", "ark_doubao_app"}
}

NETWORK_TO_FEISHU = {
    "default": "默认",
    "默认": "默认",
    "search": "已开启联网/搜索",
    "开启联网": "已开启联网/搜索",
    "已开启联网/搜索": "已开启联网/搜索",
    "未开启联网/搜索": "未开启联网/搜索",
    "不支持": "不支持",
    "不确定": "不确定",
}

FEISHU_TO_NETWORK = {
    "默认": "默认",
    "已开启联网/搜索": "开启联网",
    "未开启联网/搜索": "默认",
    "不支持": "默认",
    "不确定": "默认",
}

MODEL_OPTIONS = {"默认", "快速", "思考", "专家", "买前问", "深度搜索", "其他"}

REQUIRED_FIELDS = {
    "测试日期",
    "测试状态",
    "测试任务ID",
    "AI平台",
    "模型/模式等级",
    "联网/搜索状态",
    "账号状态",
    "用户原始问法",
    "答案文本",
    "来源/引用",
}

OPTIONAL_FIELDS = {
    "搜索的关键词数量",
    "延伸问题",
    "截图/证据链接",
}


@dataclass
class FeishuWriteResult:
    status: str
    record_id: str | None = None
    message: str = ""


@dataclass
class FeishuQuestionTask:
    record_id: str
    question: str
    provider: str
    model: str
    network_mode: str
    job_id: str | None = None
    question_id: str = ""
    sample_round: int = 1
    batch_id: str = "default"


class FeishuCliWriter:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._field_names: set[str] | None = None

    def build_payload(self, result: CollectedResult) -> dict[str, Any]:
        answer = result.answer
        if len(answer) > ANSWER_LIMIT:
            answer = answer[:ANSWER_LIMIT] + "\n...[已截断，完整答复见 artifact]"
        payload: dict[str, Any] = {
            "测试日期": feishu_datetime(result.question_time),
            "测试状态": "已测试" if result.status == "success" else "无效样本",
            "测试任务ID": result.job_id,
            "AI平台": PROVIDER_TO_FEISHU.get(result.provider, result.app_name),
            "模型/模式等级": result.model if result.model in MODEL_OPTIONS else "其他",
            "联网/搜索状态": NETWORK_TO_FEISHU.get(result.network_mode, "不确定"),
            "账号状态": result.account_status,
            "用户原始问法": result.question,
            "答案文本": answer,
            "来源/引用": result.reference_links_text or "无明确参考来源链接",
            "截图/证据链接": result.screenshot_evidence_url,
        }
        if result.search_keywords_count is not None:
            payload["搜索的关键词数量"] = result.search_keywords_count
        if result.suggested_questions:
            payload["延伸问题"] = "\n".join(result.suggested_questions)
        return {key: value for key, value in payload.items() if value not in (None, "")}

    def table_contract_status(self) -> dict[str, Any]:
        fields = self.list_fields()
        names = {field.get("name") for field in fields}
        missing_required = sorted(REQUIRED_FIELDS - names)
        missing_optional = sorted(OPTIONAL_FIELDS - names)
        return {
            "base_token": self.settings.feishu_base_token,
            "table_id": self.settings.feishu_table_id,
            "ok": not missing_required,
            "field_count": len(fields),
            "missing_required": missing_required,
            "missing_optional": missing_optional,
            "marker_field": "测试任务ID",
        }

    def list_fields(self) -> list[dict[str, Any]]:
        if not shutil.which(self.settings.feishu_cli_bin):
            raise RuntimeError("未找到 lark-cli")
        fields: list[dict[str, Any]] = []
        offset = 0
        while True:
            cmd = [
                self.settings.feishu_cli_bin,
                "base",
                "+field-list",
                "--base-token",
                self.settings.feishu_base_token,
                "--table-id",
                self.settings.feishu_table_id,
                "--offset",
                str(offset),
                "--limit",
                "100",
            ]
            completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if completed.returncode != 0:
                raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
            payload = json.loads(completed.stdout)
            data = payload.get("data", {})
            page_fields = data.get("fields", [])
            fields.extend(page_fields)
            if not data.get("has_more") and offset + len(page_fields) >= data.get("total", 0):
                return fields
            if not page_fields:
                return fields
            offset += len(page_fields)

    def write(self, result: CollectedResult, record_id: str | None = None) -> FeishuWriteResult:
        if not shutil.which(self.settings.feishu_cli_bin):
            return FeishuWriteResult(status="pending", message="未找到 lark-cli，保留本地待同步")

        existing_record_id = record_id or self.find_record_id(result.job_id)
        payload = self._filter_payload_fields(self.build_payload(result))
        cmd = [
            self.settings.feishu_cli_bin,
            "base",
            "+record-upsert",
            "--base-token",
            self.settings.feishu_base_token,
            "--table-id",
            self.settings.feishu_table_id,
            "--json",
            json.dumps(payload, ensure_ascii=False),
        ]
        if existing_record_id:
            cmd.extend(["--record-id", existing_record_id])
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if completed.returncode != 0:
            return FeishuWriteResult(
                status="failed",
                record_id=existing_record_id,
                message=completed.stderr.strip() or completed.stdout.strip(),
            )
        record_id = _extract_record_id(completed.stdout) or existing_record_id
        return FeishuWriteResult(status="done", record_id=record_id, message=completed.stdout.strip())

    def _filter_payload_fields(self, payload: dict[str, Any]) -> dict[str, Any]:
        field_names = self._available_field_names()
        return {key: value for key, value in payload.items() if key in field_names}

    def _available_field_names(self) -> set[str]:
        if self._field_names is None:
            self._field_names = {
                field.get("name")
                for field in self.list_fields()
                if isinstance(field.get("name"), str)
            }
        return self._field_names

    def list_pending_question_tasks(
        self,
        provider_filter: list[str],
        *,
        limit: int | None = None,
    ) -> list[FeishuQuestionTask]:
        fields = [
            "测试任务ID",
            "测试状态",
            "AI平台",
            "模型/模式等级",
            "联网/搜索状态",
            "用户原始问法",
        ]
        tasks: list[FeishuQuestionTask] = []
        offset = 0
        while True:
            data = self._list_records(fields=fields, offset=offset, limit=200)
            rows = _record_rows(data)
            for record_id, row in rows:
                if not record_id:
                    continue
                status = _cell_to_text(row.get("测试状态"))
                if status and status != "待测试":
                    continue
                question = _cell_to_text(row.get("用户原始问法"))
                if not question:
                    continue
                provider_text = _cell_to_text(row.get("AI平台"))
                if provider_text in FEISHU_TO_PROVIDER:
                    providers = [FEISHU_TO_PROVIDER[provider_text]]
                    providers = [provider for provider in providers if provider in provider_filter]
                else:
                    providers = provider_filter
                if not providers:
                    continue
                model = _cell_to_text(row.get("模型/模式等级")) or "默认"
                network = FEISHU_TO_NETWORK.get(_cell_to_text(row.get("联网/搜索状态")), "默认")
                job_id = _cell_to_text(row.get("测试任务ID")) or None
                for provider in providers:
                    tasks.append(
                        FeishuQuestionTask(
                            record_id=record_id,
                            question=question,
                            provider=provider,
                            model=model,
                            network_mode=network,
                            job_id=job_id,
                            question_id=record_id,
                        )
                    )
                    if limit and len(tasks) >= limit:
                        return tasks
            if not data.get("has_more") and offset + len(rows) >= data.get("total", 0):
                return tasks
            if not rows:
                return tasks
            offset += len(rows)

    def find_record_id(self, job_id: str) -> str | None:
        offset = 0
        while True:
            data = self._list_records(fields=["测试任务ID"], offset=offset, limit=200)
            rows = _record_rows(data)
            for record_id, fields in rows:
                if _cell_to_text(fields.get("测试任务ID")) == job_id:
                    return record_id
            if not data.get("has_more") and offset + len(rows) >= data.get("total", 0):
                return None
            if not rows:
                return None
            offset += len(rows)
        return None

    def _list_records(self, *, fields: list[str], offset: int, limit: int) -> dict[str, Any]:
        cmd = [
            self.settings.feishu_cli_bin,
            "base",
            "+record-list",
            "--base-token",
            self.settings.feishu_base_token,
            "--table-id",
            self.settings.feishu_table_id,
            "--offset",
            str(offset),
            "--limit",
            str(limit),
            "--format",
            "json",
        ]
        for field in fields:
            cmd.extend(["--field-id", field])
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"lark-cli 返回不是 JSON：{completed.stdout[:500]}") from exc
        return payload.get("data", {})


def _extract_record_id(output: str) -> str | None:
    try:
        payload = json.loads(output)
    except json.JSONDecodeError:
        return None
    data = payload.get("data", payload)
    record = data.get("record") if isinstance(data, dict) else None
    if isinstance(record, dict):
        return record.get("record_id") or record.get("_record_id")
    return data.get("record_id") if isinstance(data, dict) else None


def _cell_to_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts = []
        for item in value:
            if isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("name") or item.get("value") or ""))
            elif item not in (None, ""):
                parts.append(str(item))
        return "".join(parts)
    if isinstance(value, dict):
        return str(value.get("text") or value.get("name") or value.get("value") or "")
    return "" if value is None else str(value)


def _record_rows(data: dict[str, Any]) -> list[tuple[str | None, dict[str, Any]]]:
    records = data.get("records")
    if isinstance(records, list):
        return [
            (record.get("record_id") or record.get("_record_id"), record.get("fields", {}))
            for record in records
            if isinstance(record, dict)
        ]

    record_ids = data.get("record_id_list", [])
    field_names = data.get("fields", [])
    matrix = data.get("data", [])
    rows = []
    for index, values in enumerate(matrix):
        fields = dict(zip(field_names, values, strict=False))
        record_id = record_ids[index] if index < len(record_ids) else None
        rows.append((record_id, fields))
    return rows
