from __future__ import annotations

import asyncio
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

from geo_collector.config import Settings
from geo_collector.core.artifacts import ArtifactStore
from geo_collector.core.job_store import JobStore
from geo_collector.models import CollectedResult, QuestionRow
from geo_collector.providers import APP_NAMES, create_provider
from geo_collector.providers.base import WebProvider
from geo_collector.extractors.link_extractor import (
    align_links_to_source_count,
    extract_doubao_reference_cards,
    extract_doubao_references_from_completion,
    extract_links_from_text,
    extract_provider_links_from_html,
    extract_qwen_references_from_api,
    extract_reference_summary,
    format_reference_links,
)
from geo_collector.writers.feishu_cli_writer import FeishuQuestionTask
from geo_collector.writers.feishu_cli_writer import FeishuCliWriter
from geo_collector.writers.jsonl_writer import JsonlWriter


class Runner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = JobStore(settings.db_path)
        self.artifacts = ArtifactStore(settings)
        self.jsonl_writer = JsonlWriter(settings.results_path)
        self.feishu_writer = FeishuCliWriter(settings)

    async def ask(
        self,
        *,
        provider_id: str,
        question: str,
        model: str = "默认",
        network_mode: str = "默认",
        question_id: str | None = None,
        sample_round: int = 1,
        batch_id: str | None = None,
        write_feishu: bool = True,
    ) -> CollectedResult:
        provider = create_provider(provider_id, self.settings)
        try:
            await provider.open()
            await provider.ensure_logged_in()
            return await self._ask_with_open_provider(
                provider,
                provider_id=provider_id,
                question=question,
                model=model,
                network_mode=network_mode,
                question_id=question_id,
                sample_round=sample_round,
                batch_id=batch_id,
                write_feishu=write_feishu,
            )
        finally:
            await provider.close()

    async def run_csv(
        self,
        input_path: Path,
        provider_ids: list[str],
        *,
        network_mode: str = "默认",
        write_feishu: bool = True,
    ) -> list[CollectedResult]:
        rows = read_questions_csv(input_path, provider_ids, network_mode)
        results: list[CollectedResult] = []
        tasks_by_provider: dict[str, list[QuestionRow]] = defaultdict(list)
        for row in rows:
            for provider_id in row.providers:
                tasks_by_provider[provider_id].append(
                    QuestionRow(
                        question=row.question,
                        providers=[provider_id],
                        model=row.model,
                        network_mode=row.network_mode,
                        question_id=row.question_id,
                        sample_round=row.sample_round,
                        batch_id=row.batch_id,
                    )
                )
        for provider_id, provider_rows in tasks_by_provider.items():
            provider = create_provider(provider_id, self.settings)
            try:
                await provider.open()
                await provider.ensure_logged_in()
                for index, row in enumerate(provider_rows):
                    result = await self._ask_with_open_provider(
                        provider,
                        provider_id=provider_id,
                        question=row.question,
                        model=row.model,
                        network_mode=row.network_mode,
                        question_id=row.question_id,
                        sample_round=row.sample_round,
                        batch_id=row.batch_id,
                        write_feishu=write_feishu,
                    )
                    results.append(result)
                    await self._sleep_between_tasks(index, len(provider_rows))
            finally:
                await provider.close()
        return results

    async def run_feishu(
        self,
        provider_ids: list[str],
        *,
        limit: int | None = None,
        write_feishu: bool = True,
    ) -> list[CollectedResult]:
        tasks = self.feishu_writer.list_pending_question_tasks(provider_ids, limit=limit)
        results: list[CollectedResult] = []
        tasks_by_provider: dict[str, list[FeishuQuestionTask]] = defaultdict(list)
        for task in tasks:
            tasks_by_provider[task.provider].append(task)
        for provider_id, provider_tasks in tasks_by_provider.items():
            provider = create_provider(provider_id, self.settings)
            try:
                await provider.open()
                await provider.ensure_logged_in()
                for index, task in enumerate(provider_tasks):
                    result = await self._ask_with_open_provider(
                        provider,
                        provider_id=task.provider,
                        question=task.question,
                        model=task.model,
                        network_mode=task.network_mode,
                        question_id=task.question_id,
                        sample_round=task.sample_round,
                        batch_id=task.batch_id,
                        write_feishu=False,
                    )
                    if write_feishu:
                        write_result = self.feishu_writer.write(result, record_id=task.record_id)
                        self.store.update_feishu_status(
                            result.job_id,
                            write_result.status,
                            write_result.record_id,
                        )
                        if write_result.status != "done":
                            raise RuntimeError(f"飞书回填失败：{write_result.message}")
                    results.append(result)
                    await self._sleep_between_tasks(index, len(provider_tasks))
            finally:
                await provider.close()
        return results

    async def _sleep_between_tasks(self, index: int, total: int) -> None:
        if index >= total - 1:
            return
        pause_every = max(0, self.settings.provider_pause_every)
        pause_seconds = max(0, self.settings.provider_pause_seconds)
        if pause_every and pause_seconds and (index + 1) % pause_every == 0:
            # D58 修订：长暂停在 [pause_seconds, pause_seconds_max] 内随机（max 未配置则固定）
            pause_upper = max(pause_seconds, self.settings.provider_pause_seconds_max)
            await asyncio.sleep(random.randint(pause_seconds, pause_upper))
        delay_min = max(0, self.settings.provider_delay_min)
        delay_max = max(delay_min, self.settings.provider_delay_max)
        if delay_max <= 0:
            return
        await asyncio.sleep(random.randint(delay_min, delay_max))

    async def _ask_with_open_provider(
        self,
        provider: WebProvider,
        *,
        provider_id: str,
        question: str,
        model: str,
        network_mode: str,
        write_feishu: bool,
        question_id: str | None = None,
        sample_round: int = 1,
        batch_id: str | None = None,
    ) -> CollectedResult:
        app_name = APP_NAMES.get(provider_id, provider_id)
        channel = provider_id
        job = self.store.upsert_job(
            question=question,
            provider=provider_id,
            app_name=app_name,
            model=model,
            network_mode=network_mode,
            question_id=question_id,
            channel=channel,
            sample_round=sample_round,
            batch_id=batch_id or self.settings.default_batch_id,
        )
        if job.status == "success":
            result = self._result_from_db(job.id)
            if result and self._is_valid_result(result):
                if write_feishu:
                    self._write_feishu(result)
                return result

        artifact_dir = self.artifacts.prepare_job_dir(provider_id, job.id)
        self.artifacts.write_input(
            artifact_dir,
            {
                "job_id": job.id,
                "provider": provider_id,
                "question": question,
                "model": model,
                "network_mode": network_mode,
                "question_id": question_id or question,
                "channel": channel,
                "sample_round": sample_round,
                "batch_id": batch_id or self.settings.default_batch_id,
            },
        )
        self.store.mark_running(job.id, str(artifact_dir))
        try:
            await provider.new_chat()
            selected_model = await provider.set_model(model)
            selected_network_mode = await provider.set_network_mode(network_mode)
            result = await provider.ask(question, job_id=job.id, artifact_dir=str(artifact_dir))
            self._ensure_valid_result(result)
            result.model = selected_model
            result.network_mode = selected_network_mode
            self.artifacts.write_result(result)
            self.store.save_result(result)
            self.jsonl_writer.write(result)
            self.store.mark_finished(job.id, "success")
            if write_feishu:
                self._write_feishu(result)
            return result
        except NotImplementedError as exc:
            message = str(exc)
            self.artifacts.write_error(artifact_dir, message)
            self.store.mark_finished(job.id, "failed", message)
            raise
        except Exception as exc:
            message = str(exc)
            self.artifacts.write_error(artifact_dir, message)
            self.store.mark_finished(job.id, "failed", message)
            raise

    def retry_failed_jobs(self) -> int:
        jobs = self.store.list_jobs({"failed", "partial_success"})
        for job in jobs:
            self.store._update_job(job.id, status="pending", error_message="")
            self.store.increment_retry(job.id)
        return len(jobs)

    def resume_provider(self, provider_id: str) -> int:
        return self.store.reset_paused(provider_id)

    def sync_feishu(self, from_path: Path | None = None, batch_id: str | None = None) -> int:
        if from_path:
            return self._sync_feishu_from_jsonl(from_path)

        synced = 0
        for row in self.store.list_results({"pending", "failed"}, batch_id=batch_id):
            result = self._result_from_artifact(row)
            if not result:
                continue
            write_result = self._write_feishu(result)
            if write_result:
                synced += 1
        return synced

    @staticmethod
    def _references_from_network_bodies(artifact_dir: Path, provider: str) -> list:
        bodies_dir = artifact_dir / "network_bodies"
        if not bodies_dir.exists():
            return []
        parser = (
            extract_doubao_references_from_completion
            if provider == "doubao"
            else extract_qwen_references_from_api
            if provider == "qwen"
            else None
        )
        if parser is None:
            return []
        for body_file in sorted(bodies_dir.glob("*.txt")):
            try:
                raw = body_file.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            links = parser(raw)
            if links:
                return links
        return []

    @staticmethod
    def _references_from_qwen_history(artifact_dir: Path) -> list:
        history_path = artifact_dir / "history_msg_list.json"
        if not history_path.exists():
            return []
        try:
            envelope = json.loads(history_path.read_text(encoding="utf-8"))
        except Exception:
            return []
        if envelope.get("status") != 200:
            return []
        text = envelope.get("text") or ""
        return extract_qwen_references_from_api(text)

    def repair_references(
        self,
        provider_ids: list[str],
        *,
        write_feishu: bool = True,
        force_feishu: bool = False,
    ) -> int:
        repaired = 0
        provider_filter = set(provider_ids)
        for result_path in sorted(self.settings.runs_dir.glob("*/job_*/result.json")):
            result = CollectedResult.model_validate_json(result_path.read_text(encoding="utf-8"))
            if provider_filter and result.provider not in provider_filter:
                continue
            artifact_dir = Path(result.artifact_dir or result_path.parent)
            html_path = artifact_dir / "sources_expanded.html"
            if not html_path.exists():
                html_path = artifact_dir / "final.html"
            final_html = html_path.read_text(encoding="utf-8") if html_path.exists() else ""
            copied_path = artifact_dir / "copied.md"
            copied = copied_path.read_text(encoding="utf-8") if copied_path.exists() else ""
            context = "\n".join([result.answer, copied, final_html])

            # 优先用留存的接口响应体（最权威、不依赖前端类名），无则回退 DOM / 文本。
            links = []
            reference_source = ""
            if result.provider == "qwen":
                links = self._references_from_qwen_history(artifact_dir)
                reference_source = "history_api" if links else ""
            if not links:
                links = self._references_from_network_bodies(artifact_dir, result.provider)
                reference_source = "network" if links else reference_source
            if not links:
                if self._should_skip_unsafe_doubao_dom_repair(result, artifact_dir, final_html):
                    continue
                if result.provider == "doubao":
                    links = extract_doubao_reference_cards(final_html)
                else:
                    links = extract_provider_links_from_html(result.provider, final_html)
                reference_source = "dom" if links else ""
            if not links:
                links = extract_links_from_text(copied or result.answer)
                reference_source = "text" if links else reference_source

            summary = extract_reference_summary(context)
            links = align_links_to_source_count(links, summary)
            reference_text = format_reference_links(links, summary)
            unchanged = (
                [link.model_dump(mode="json") for link in links]
                == [link.model_dump(mode="json") for link in result.reference_links]
                and reference_text == result.reference_links_text
            )
            if unchanged and not (write_feishu and force_feishu):
                continue

            result.reference_links = links
            result.reference_links_text = reference_text
            result.reference_source = reference_source or result.reference_source
            if not unchanged:
                self.artifacts.write_result(result)
                self.store.save_result(result)
            if write_feishu:
                write_result = self.feishu_writer.write(result)
                self.store.update_feishu_status(
                    result.job_id,
                    write_result.status,
                    write_result.record_id,
                )
            repaired += 1
        return repaired

    @staticmethod
    def _should_skip_unsafe_doubao_dom_repair(
        result: CollectedResult,
        artifact_dir: Path,
        html_text: str,
    ) -> bool:
        if result.provider != "doubao":
            return False
        if result.conversation_id and result.conversation_id in html_text:
            return False
        if result.answer_message_id and result.answer_message_id in html_text:
            return False
        bodies_dir = artifact_dir / "network_bodies"
        if bodies_dir.exists() and any(bodies_dir.glob("*.txt")):
            return False
        reason = (
            "skip repair: doubao DOM artifact has no conversation_id/message_id evidence "
            "and no network_bodies; manual verification required"
        )
        (artifact_dir / "repair_references_skipped.txt").write_text(reason, encoding="utf-8")
        return True

    def _sync_feishu_from_jsonl(self, from_path: Path) -> int:
        synced = 0
        if not from_path.exists():
            raise FileNotFoundError(f"找不到结果文件：{from_path}")
        with from_path.open("r", encoding="utf-8") as fp:
            for line in fp:
                if not line.strip():
                    continue
                payload = json.loads(line)
                result = CollectedResult.model_validate(payload)
                if self._write_feishu(result):
                    synced += 1
        return synced

    def _write_feishu(self, result: CollectedResult) -> bool:
        write_result = self.feishu_writer.write(result)
        self.store.update_feishu_status(result.job_id, write_result.status, write_result.record_id)
        return write_result.status == "done"

    @staticmethod
    def _ensure_valid_result(result: CollectedResult) -> None:
        if Runner._is_valid_result(result):
            return
        raise RuntimeError("未生成有效答案，已阻止回填")

    @staticmethod
    def _is_valid_result(result: CollectedResult) -> bool:
        answer = _normalize_answer(result.answer)
        question = _normalize_answer(result.question)
        if not answer:
            return False
        if answer == question:
            return False
        invalid_markers = (
            "出了点问题，请稍后重试",
            "未生成有效答案",
            "rate limited",
            "STREAM_ERROR",
        )
        return not any(marker in result.answer for marker in invalid_markers)

    def _result_from_db(self, job_id: str) -> CollectedResult | None:
        for row in self.store.list_results():
            if row["job_id"] == job_id:
                return self._result_from_artifact(row)
        return None

    @staticmethod
    def _result_from_artifact(row: dict) -> CollectedResult | None:
        result_path = Path(row["artifact_dir"]) / "result.json"
        if not result_path.exists():
            return None
        return CollectedResult.model_validate_json(result_path.read_text(encoding="utf-8"))


def read_questions_csv(
    input_path: Path,
    default_providers: list[str],
    default_network_mode: str,
) -> list[QuestionRow]:
    rows: list[QuestionRow] = []
    with input_path.open("r", encoding="utf-8-sig", newline="") as fp:
        reader = csv.DictReader(fp)
        for raw in reader:
            question = (raw.get("question") or "").strip()
            if not question:
                continue
            providers_raw = (raw.get("providers") or "").strip()
            providers = _split_csv_cell(providers_raw) or default_providers
            model = (raw.get("model") or "默认").strip()
            network_mode = (raw.get("network_mode") or default_network_mode).strip()
            rows.append(
            QuestionRow(
                    question=question,
                    providers=providers,
                    model=model,
                    network_mode=network_mode,
                    question_id=(raw.get("question_id") or raw.get("问题ID") or question).strip(),
                    sample_round=_parse_int(raw.get("sample_round") or raw.get("轮次"), 1),
                    batch_id=(raw.get("batch_id") or raw.get("批次ID") or "default").strip(),
                )
            )
    return rows


def _split_csv_cell(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_int(value: str | None, default: int) -> int:
    try:
        return int(str(value or "").strip() or default)
    except ValueError:
        return default


def _normalize_answer(text: str) -> str:
    return "".join((text or "").split())
