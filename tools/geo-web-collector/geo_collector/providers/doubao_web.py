from __future__ import annotations

import json
import re
import base64
from pathlib import Path

from geo_collector.config import Settings
from geo_collector.core.time import now_local
from geo_collector.core.verification import (
    record_verification_event,
    wait_for_manual_verification_if_present,
)
from geo_collector.core.waiters import wait_until_answer_finished
from geo_collector.extractors.answer_extractor import (
    INPUT_SELECTORS,
    NEW_CHAT_SELECTORS,
    SEND_SELECTORS,
    click_last_copy_button,
    first_visible,
    last_assistant_locator,
)
from geo_collector.extractors.clipboard_extractor import read_clipboard
from geo_collector.extractors.link_extractor import (
    align_links_to_source_count,
    doubao_completion_has_finished_answer,
    extract_doubao_answer_from_completion,
    extract_doubao_reference_cards,
    extract_doubao_references_from_completion,
    extract_doubao_suggested_questions_from_completion,
    extract_links_from_page_records,
    extract_links_from_html,
    extract_provider_links_from_html,
    extract_reference_summary,
    extract_links_from_text,
    extract_suggested_questions,
    format_reference_links,
)
from geo_collector.extractors.network_recorder import NetworkRecorder
from geo_collector.models import CollectedResult
from geo_collector.providers.playwright_base import PlaywrightWebProvider


class DoubaoWebProvider(PlaywrightWebProvider):
    provider_id = "doubao"
    app_name = "豆包"
    start_url = "https://www.doubao.com/chat/"
    # 回答结束后留存这些接口的响应体，作为参考来源的权威数据源
    completion_url_patterns = ["/chat/completion"]

    MODEL_MAP = {
        "默认": "默认",
        "快速": "快速",
        "思考": "思考",
        "专家": "专家",
        "深度搜索": "深度搜索",
    }

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.network_label = "默认"
        self.new_chat_url = ""

    async def ensure_logged_in(self) -> None:
        login_hint = self.page.locator('text=/登录|扫码|验证码|手机号/').first
        input_box = await first_visible(self.page, INPUT_SELECTORS, timeout=2500)
        if input_box:
            return None
        try:
            if await login_hint.is_visible(timeout=1000):
                raise RuntimeError("login_required")
        except RuntimeError:
            raise
        except Exception:
            pass

    async def new_chat(self) -> None:
        await self._go_to_new_chat_entry()
        for _ in range(3):
            input_box = await first_visible(self.page, INPUT_SELECTORS, timeout=4000)
            if input_box and not self._is_conversation_url() and await self._input_is_empty(input_box):
                self.new_chat_url = self.page.url
                return

            button = await first_visible(self.page, NEW_CHAT_SELECTORS, timeout=1200)
            if button:
                await button.click()
                await self.page.wait_for_timeout(1200)
                continue

            await self._go_to_new_chat_entry()

        raise RuntimeError(f"无法确认已进入{self.app_name}新对话，已停止采集以避免上下文污染")

    async def set_model(self, model: str | None) -> str:
        return self.MODEL_MAP.get(model or "默认", "其他")

    async def set_network_mode(self, network_mode: str) -> str:
        if network_mode in {"default", "默认", ""}:
            self.network_label = "默认"
        else:
            self.network_label = "已开启联网/搜索"
        return self.network_label

    async def ask(self, question: str, *, job_id: str, artifact_dir: str) -> CollectedResult:
        artifact_path = Path(artifact_dir)
        recorder = NetworkRecorder(
            artifact_path / "network.jsonl",
            capture_patterns=self.completion_url_patterns,
        )
        await recorder.attach(self.page)
        (artifact_path / "new_chat_state.json").write_text(
            json.dumps(
                {
                    "url_before_question": self.new_chat_url,
                    "conversation_url_before_question": self._is_conversation_url(),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        input_box = await first_visible(self.page, INPUT_SELECTORS, timeout=8000)
        if not input_box:
            raise RuntimeError("找不到提问输入框，可能未登录或页面结构已变化")
        await input_box.click()
        try:
            await input_box.fill(question)
        except Exception:
            await self.page.keyboard.insert_text(question)

        send_button = await first_visible(self.page, SEND_SELECTORS, timeout=1200)
        if send_button:
            await send_button.click()
        else:
            await self.page.keyboard.press("Enter")

        await wait_for_manual_verification_if_present(self.page, artifact_path)
        message_locator = await self.last_answer_locator()
        answer_text = await wait_until_answer_finished(self.page, message_locator)
        initial_html = await self.page.content()
        await recorder.dump_matched_bodies(artifact_path / "network_bodies")
        self._raise_for_stream_error(artifact_path)
        reference_source = "network"
        links = self._references_from_network_bodies(artifact_path)
        if not links:
            reference_source = "dom"
            links = await self._extract_reference_links_from_expanded_ui(artifact_path)
        final_html = await self.page.content()
        (artifact_path / "final.html").write_text(final_html, encoding="utf-8")
        await self._save_screenshot(artifact_path)

        copied = ""
        if await click_last_copy_button(self.page):
            try:
                copied = await read_clipboard(self.page)
            except Exception:
                copied = ""
        answer = await self.extract_answer_text(
            question,
            self._answer_from_network_bodies(artifact_path) or copied.strip() or answer_text,
        )
        if not links:
            reference_source = "text"
            links = extract_links_from_text(copied or answer)
        if not links:
            reference_source = "html"
            links = extract_provider_links_from_html(self.provider_id, final_html)
        if not links:
            reference_source = "html"
            links = extract_links_from_html(final_html)

        suggested_questions = (
            self._suggested_questions_from_network_bodies(artifact_path)
            or extract_suggested_questions(final_html, answer)
        )
        source_summary = extract_reference_summary("\n".join([answer, initial_html, final_html]))
        links = align_links_to_source_count(links, source_summary)
        return CollectedResult(
            job_id=job_id,
            question_time=now_local(),
            app_name=self.app_name,
            provider=self.provider_id,
            model="默认",
            network_mode=self.network_label,
            account_status="已登录",
            question=question,
            answer=answer,
            reference_links=links,
            reference_links_text=format_reference_links(links, source_summary),
            reference_source=reference_source,
            conversation_id=self._conversation_id_from_url(),
            answer_message_id=await self._answer_message_id(),
            status="success",
            artifact_dir=artifact_dir,
            copied_markdown=copied,
            search_keywords=None,
            search_keywords_count=_extract_search_keyword_count(final_html + "\n" + answer),
            suggested_questions=suggested_questions or None,
        )

    async def last_answer_locator(self):
        return await last_assistant_locator(self.page)

    async def extract_answer_text(self, question: str, fallback_text: str) -> str:
        return fallback_text

    async def _save_screenshot(self, artifact_path: Path) -> None:
        if not getattr(self.settings, "save_screenshots", False):
            return
        target = artifact_path / "final.png"
        try:
            await self.page.screenshot(
                path=str(target),
                full_page=True,
                timeout=10000,
            )
            return
        except Exception as exc:
            (artifact_path / "screenshot_error.txt").write_text(str(exc), encoding="utf-8")
            try:
                await self.page.screenshot(
                    path=str(target),
                    full_page=False,
                    timeout=5000,
                )
                return
            except Exception as fallback_exc:
                (artifact_path / "screenshot_error.txt").write_text(
                    f"{exc}\n\nfallback: {fallback_exc}",
                    encoding="utf-8",
                )
        try:
            session = await self.context.new_cdp_session(self.page)
            payload = await session.send(
                "Page.captureScreenshot",
                {"format": "png", "fromSurface": True, "captureBeyondViewport": False},
            )
            target.write_bytes(base64.b64decode(payload["data"]))
        except Exception as cdp_exc:
            previous = (artifact_path / "screenshot_error.txt").read_text(encoding="utf-8")
            (artifact_path / "screenshot_error.txt").write_text(
                f"{previous}\n\ncdp_fallback: {cdp_exc}",
                encoding="utf-8",
            )

    def _parse_network_references(self, body_text: str) -> list:
        """从发问接口响应体解析参考来源；子类按平台覆写。"""
        return extract_doubao_references_from_completion(body_text)

    def _references_from_network_bodies(self, artifact_path: Path) -> list:
        bodies_dir = artifact_path / "network_bodies"
        if not bodies_dir.exists():
            return []
        for body_file in sorted(bodies_dir.glob("*.txt")):
            try:
                raw = body_file.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            links = self._parse_network_references(raw)
            if links:
                return links
        return []

    def _answer_from_network_bodies(self, artifact_path: Path) -> str:
        bodies_dir = artifact_path / "network_bodies"
        if not bodies_dir.exists():
            return ""
        for body_file in sorted(bodies_dir.glob("*.txt")):
            try:
                raw = body_file.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            answer = extract_doubao_answer_from_completion(raw)
            if answer:
                return answer
        return ""

    def _suggested_questions_from_network_bodies(self, artifact_path: Path) -> list[str]:
        bodies_dir = artifact_path / "network_bodies"
        if not bodies_dir.exists():
            return []
        for body_file in sorted(bodies_dir.glob("*.txt")):
            try:
                raw = body_file.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            questions = extract_doubao_suggested_questions_from_completion(raw)
            if questions:
                return questions
        return []

    def _raise_for_stream_error(self, artifact_path: Path) -> None:
        bodies_dir = artifact_path / "network_bodies"
        if not bodies_dir.exists():
            return
        for body_file in sorted(bodies_dir.glob("*.txt")):
            try:
                raw = body_file.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            if "STREAM_ERROR" not in raw:
                continue
            if self._has_finished_answer_after_error(bodies_dir, body_file):
                continue
            if any(marker in raw for marker in ("rate limited", '"type":"verify"', "verify_scene")):
                record_verification_event(
                    artifact_path,
                    "detected",
                    source="network",
                    reason="rate_limited_verify",
                )
                raise RuntimeError("豆包接口返回校验 / 限流，未生成有效答案")
            raise RuntimeError("豆包接口返回 STREAM_ERROR，未生成有效答案")

    def _has_finished_answer_after_error(self, bodies_dir: Path, error_file: Path) -> bool:
        for body_file in sorted(bodies_dir.glob("*.txt")):
            if body_file <= error_file:
                continue
            try:
                raw = body_file.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            if doubao_completion_has_finished_answer(raw):
                return True
        return False

    async def _extract_reference_links_from_expanded_ui(self, artifact_path: Path) -> list:
        selectors = [
            r"text=/参考\s*\d+\s*篇资料/",
            r"text=/\d+\s*篇来源/",
            r"text=/\d+\s*条来源/",
            r"text=/来源/",
            r"text=/资料/",
        ]
        for selector in selectors:
            try:
                locator = self.page.locator(selector)
                count = await locator.count()
            except Exception:
                continue
            for index in range(min(count, 5) - 1, -1, -1):
                try:
                    await locator.nth(index).click(timeout=1200, force=True)
                    await self.page.wait_for_timeout(1200)
                    await self._scroll_expanded_reference_panel()
                    records = await self._collect_link_records_from_page()
                    links = extract_links_from_page_records(records, self.provider_id)
                    if not links:
                        links = extract_doubao_reference_cards(await self.page.content())
                    if links:
                        (artifact_path / "sources_expanded.html").write_text(
                            await self.page.content(),
                            encoding="utf-8",
                        )
                        return links
                except Exception:
                    continue
        return []

    async def _scroll_expanded_reference_panel(self) -> None:
        for _ in range(3):
            try:
                await self.page.evaluate(
                    """
                    () => {
                      const scrollables = Array.from(document.querySelectorAll("*"))
                        .filter((node) => node.scrollHeight > node.clientHeight + 80);
                      for (const node of scrollables) node.scrollTop = node.scrollHeight;
                      window.scrollTo(0, document.body.scrollHeight);
                    }
                    """
                )
                await self.page.wait_for_timeout(500)
            except Exception:
                return

    async def _collect_link_records_from_page(self) -> list[dict[str, str]]:
        return await self.page.evaluate(
            """
            () => {
              const records = [];
              const text = (node) => (node?.innerText || node?.textContent || "")
                .replace(/\\s+/g, " ")
                .trim();
              const sourceCards = Array.from(document.querySelectorAll("a.search-lIUYwC[href]"));
              for (const node of sourceCards) {
                records.push({
                  title: text(node.querySelector('[class*="search-item-title-"]')) || text(node),
                  url: node.href || node.getAttribute("href"),
                  source: text(node.querySelector('[class*="footer-title-"]')),
                  citation: text(node.querySelector('[class*="footer-citation-"]')),
                  snippet: text(node.querySelector('[class*="search-item-summary-"]')),
                });
              }
              if (records.length) return records;

              const push = (node, url) => {
                if (!url || !/^https?:\\/\\//.test(url)) return;
                const title =
                  (node.innerText || node.textContent || node.getAttribute("aria-label") ||
                   node.getAttribute("title") || "").replace(/\\s+/g, " ").trim();
                records.push({ title, url });
              };
              for (const node of document.querySelectorAll("a[href]")) {
                push(node, node.href || node.getAttribute("href"));
              }
              const attrs = ["data-url", "data-href", "data-link", "data-target", "data-source-url"];
              for (const node of document.querySelectorAll("*")) {
                for (const attr of attrs) {
                  const value = node.getAttribute(attr);
                  if (value) push(node, value);
                }
              }
              return records;
            }
            """
        )

    async def _go_to_new_chat_entry(self) -> None:
        await self.page.goto(self.start_url, wait_until="domcontentloaded")
        await self.page.wait_for_timeout(1000)

    def _is_conversation_url(self) -> bool:
        return bool(re.search(r"/chat/[^/?#]+", self.page.url))

    def _conversation_id_from_url(self) -> str | None:
        match = re.search(r"/chat/([^/?#]+)", self.page.url)
        return match.group(1) if match else None

    async def _answer_message_id(self) -> str | None:
        try:
            locator = await self.last_answer_locator()
            return await locator.get_attribute("data-message-id", timeout=800)
        except Exception:
            return None

    async def _input_is_empty(self, input_box) -> bool:
        placeholder_texts = {"向豆包提问", "向千问提问", "给 DeepSeek 发送消息", "有问题，尽管问"}
        try:
            value = await input_box.input_value(timeout=800)
            normalized = value.replace("\ufeff", "").strip()
            return normalized == "" or normalized in placeholder_texts
        except Exception:
            try:
                text = await input_box.inner_text(timeout=800)
                normalized = text.replace("\ufeff", "").strip()
                return normalized == "" or normalized in placeholder_texts
            except Exception:
                return False


def extract_doubao_search_keywords(text: str) -> list[str]:
    import re

    patterns = [
        r"为你搜索\s*\d+\s*条相关结果[:：]?\s*([^\n<]+)",
        r"搜索关键词[:：]\s*([^\n<]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if not match:
            continue
        raw = match.group(1)
        parts = re.split(r"[，,、;；\s]+", raw)
        return [part.strip("「」\"' ") for part in parts if part.strip("「」\"' ")]
    return []


def _extract_search_keyword_count(text: str) -> int | None:
    match = re.search(r"搜索\s*(\d+)\s*个关键词", text)
    return int(match.group(1)) if match else None
