from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from geo_collector.models import ReferenceLink


MARKDOWN_LINK_RE = re.compile(r"\[([^\]]{1,200})\]\((https?://[^)\s]+)\)")
PLAIN_URL_RE = re.compile(r"https?://[^\s<>)\"']+")
UNWRAP_KEYS = ("target", "url", "u", "link", "to", "redirect_url")
QWEN_ORIGINAL_URL_KEYS = (
    "raw_url",
    "sourceUrl",
    "source_url",
    "originalUrl",
    "original_url",
    "originUrl",
    "origin_url",
    "targetUrl",
    "target_url",
    "url",
)
JSON_SCRIPT_RE = re.compile(
    r'<script[^>]+type=["\']application/json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
SOURCE_SUMMARY_PATTERNS = (
    re.compile(r"(?:搜索\s*\d+\s*个关键词，)?参考\s*(?P<count>\d+)\s*篇资料"),
    re.compile(r"(?P<count>\d+)\s*篇来源"),
    re.compile(r"(?P<count>\d+)\s*条来源"),
    re.compile(r"(?:已阅读|已搜索到)\s*(?P<count>\d+)\s*个网页"),
)
STATIC_SUFFIXES = (
    ".css",
    ".js",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".webp",
    ".woff",
    ".woff2",
    ".ttf",
    ".ico",
    ".dmg",
    ".zip",
)
NON_REFERENCE_HOST_PARTS = (
    "alicdn.com",
    "qianwen.com",
    "tongyi.com",
    "doubao.com",
    "ibytedapm.com",
    "byte",
    "volccdn.com",
    "volces.com",
    "deepseek.com",
    "effirst.com",
    "track.uc.cn",
    "mmstat.com",
    "w3.org",
    "zimgs.cn",
    "alicdn-inc.com",
    "sm.cn",
    "quark.cn",
)
VOID_HTML_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._current_href: str | None = None
        self._text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self._current_href = href
            self._text_parts = []

    def handle_data(self, data: str) -> None:
        if self._current_href:
            self._text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._current_href:
            title = "".join(self._text_parts).strip()
            self.links.append((title, self._current_href))
            self._current_href = None
            self._text_parts = []


def extract_page_link_records(html_text: str) -> list[dict[str, str]]:
    parser = _AnchorParser()
    parser.feed(html_text)
    return [{"title": title, "url": href} for title, href in parser.links]


class _DoubaoReferenceCardParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[dict[str, str]] = []
        self._card: dict[str, str] | None = None
        self._card_depth = 0
        self._field: str | None = None
        self._field_depth = 0
        self._field_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        class_text = attr_map.get("class") or ""
        classes = class_text.split()
        if self._card is None and tag.lower() == "a" and self._is_card_link(classes):
            href = attr_map.get("href") or ""
            if href:
                self._card = {"url": href, "title": "", "source": "", "citation": "", "snippet": ""}
                self._card_depth = 1
            return

        if self._card is None:
            return

        if tag.lower() in VOID_HTML_TAGS:
            return

        self._card_depth += 1
        field = self._field_from_classes(classes)
        if field:
            self._field = field
            self._field_depth = self._card_depth
            self._field_parts = []

    def handle_data(self, data: str) -> None:
        if self._card is not None and self._field:
            self._field_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._card is None:
            return

        if self._field and self._card_depth == self._field_depth:
            self._card[self._field] = _normalize_space("".join(self._field_parts))
            self._field = None
            self._field_depth = 0
            self._field_parts = []

        if tag.lower() == "a" and self._card_depth == 1:
            self.records.append(self._card)
            self._card = None
            self._card_depth = 0
            return

        self._card_depth = max(0, self._card_depth - 1)

    @staticmethod
    def _is_card_link(classes: list[str]) -> bool:
        return any(item == "search-lIUYwC" or item.startswith("search-") for item in classes)

    @staticmethod
    def _field_from_classes(classes: list[str]) -> str | None:
        for item in classes:
            if item.startswith("search-item-title-"):
                return "title"
            if item.startswith("search-item-summary-"):
                return "snippet"
            if item.startswith("footer-title-"):
                return "source"
            if item.startswith("footer-citation-"):
                return "citation"
        return None


def extract_doubao_reference_records(html_text: str) -> list[dict[str, str]]:
    parser = _DoubaoReferenceCardParser()
    parser.feed(html_text)
    return _sort_doubao_records(parser.records)


# 浏览器 / CDP 常把缺 charset 的 text/* 响应按 cp1252（Windows-1252）或 latin-1
# 解码，导致 UTF-8 被解坏（如 0x85 → … U+2026）。还原时用同一编码反向编回字节再
# 按 UTF-8 解码即可。cp1252 优先（它含 0x80–0x9F 的特殊映射），失败再退 latin-1。
_RECOVER_ENCODINGS = ("cp1252", "latin-1")


def _recover_completion_text(raw: str) -> str:
    """把被错误 charset 解码的接口响应体还原回正确的 UTF-8 文本；
    已是正常 UTF-8 的输入原样返回。整体还原失败（正常字符与乱码混合）时
    逐字符重建字节，互不影响。"""
    for encoding in _RECOVER_ENCODINGS:
        try:
            candidate = raw.encode(encoding).decode("utf-8")
            if _recovery_score(candidate) > _recovery_score(raw):
                return candidate
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue

    buffer = bytearray()
    for char in raw:
        for encoding in _RECOVER_ENCODINGS:
            try:
                buffer += char.encode(encoding)
                break
            except UnicodeEncodeError:
                continue
        else:  # 正常 UTF-8 字符（>0xFF 且不在 cp1252/latin-1 内），原样保留
            buffer += char.encode("utf-8")
    candidate = buffer.decode("utf-8", errors="replace")
    return candidate if _recovery_score(candidate) > _recovery_score(raw) else raw


def _recovery_score(value: str) -> int:
    cjk = sum(1 for char in value if "\u4e00" <= char <= "\u9fff")
    replacement = value.count("\ufffd")
    mojibake_markers = sum(1 for char in value if char in "ÃÂäåæçèéêëìíîïðñòóôõöùúûüýþÿ")
    return cjk * 4 - replacement * 20 - mojibake_markers


def _iter_sse_data_objects(text: str):
    """逐行解析 SSE 流中的 `data: {json}`，产出已解析的 JSON 对象。"""
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if not payload or payload == "{}":
            continue
        try:
            yield json.loads(payload)
        except json.JSONDecodeError:
            continue


def _walk_dicts(value: Any, predicate, out: list[dict]) -> None:
    if isinstance(value, dict):
        if predicate(value):
            out.append(value)
        for child in value.values():
            _walk_dicts(child, predicate, out)
    elif isinstance(value, list):
        for item in value:
            _walk_dicts(item, predicate, out)


def extract_doubao_references_from_completion(raw: str) -> list[ReferenceLink]:
    """从豆包 /chat/completion 的 SSE 响应体解析参考来源。

    每条来源是带 index/title/url/sitename/summary/doc_id 的对象，index 即网页端
    参考面板的引用序号；按 index 去重并排序即还原面板那一份（同一 URL 在不同 index
    下会保留，和网页端「参考 N 篇」逐条一致）。"""
    text = _recover_completion_text(raw)
    records: list[dict] = []
    for obj in _iter_sse_data_objects(text):
        _walk_dicts(
            obj,
            lambda d: isinstance(d.get("url"), str) and "index" in d and "doc_id" in d,
            records,
        )
    by_index: dict[int, dict] = {}
    for rec in records:
        try:
            idx = int(rec.get("index"))
        except (TypeError, ValueError):
            continue
        by_index.setdefault(idx, rec)
    links: list[ReferenceLink] = []
    for idx in sorted(by_index):
        rec = by_index[idx]
        raw_url = rec.get("url") or ""
        if not is_reference_url(raw_url, "doubao"):
            continue
        url = clean_url(raw_url)
        if not url:
            continue
        links.append(
            ReferenceLink(
                title=(rec.get("title") or rec.get("sitename") or None),
                raw_url=raw_url,
                url=url,
                snippet=(rec.get("summary") or None),
            )
        )
    return links


def extract_doubao_answer_from_completion(raw: str) -> str:
    """从豆包 /chat/completion 的 SSE 响应体拼出助手回答文本。"""
    text = _recover_completion_text(raw)
    parts: list[str] = []
    for obj in _iter_sse_data_objects(text):
        for item in _doubao_answer_chunks(obj):
            if item:
                parts.append(item)
    return _normalize_answer_text("".join(parts))


def extract_doubao_suggested_questions_from_completion(raw: str) -> list[str]:
    text = _recover_completion_text(raw)
    seen: set[str] = set()
    questions: list[str] = []
    for obj in _iter_sse_data_objects(text):
        for value in _doubao_suggested_question_items(obj):
            clean = _normalize_space(value).strip("　 ")
            if clean and clean not in seen:
                seen.add(clean)
                questions.append(clean)
    return questions


def doubao_completion_has_finished_answer(raw: str) -> bool:
    text = _recover_completion_text(raw)
    has_answer = False
    has_finish = False
    for obj in _iter_sse_data_objects(text):
        if any(_doubao_answer_chunks(obj)):
            has_answer = True
        if _doubao_message_finished(obj):
            has_finish = True
    return has_answer and has_finish


def extract_qwen_references_from_api(raw: str) -> list[ReferenceLink]:
    """从通义千问 /api/v2/chat 的响应体解析参考来源。

    千问网页端常把来源渲染为 page.sm.cn / 夸克卡片页，这不是原始来源链接；
    历史消息与新响应里的 meta_data.sources / source_group_web 才包含 raw_url/url。"""
    text = _recover_completion_text(raw)
    records: list[dict] = []
    for obj in _iter_sse_data_objects(text):
        _collect_qwen_source_records(obj, records)
    if not records:
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = None
        if payload is not None:
            _collect_qwen_source_records(payload, records)
    links: list[ReferenceLink] = []
    seen: set[str] = set()
    for rec in records:
        raw_url = _first_text(rec, QWEN_ORIGINAL_URL_KEYS) or ""
        if not is_reference_url(raw_url, "qwen"):
            continue
        url = clean_url(raw_url)
        if not url or url in seen:
            continue
        seen.add(url)
        links.append(
            ReferenceLink(
                title=(rec.get("title") or None),
                raw_url=raw_url,
                url=url,
                snippet=(rec.get("intro") or None),
            )
        )
    return links


def _doubao_answer_chunks(value: Any) -> list[str]:
    chunks: list[str] = []
    if isinstance(value, dict):
        if set(value) == {"text"} and isinstance(value.get("text"), str):
            chunks.append(value["text"])
        content = value.get("content")
        if isinstance(content, dict):
            model_content = content.get("model_content")
            if isinstance(model_content, str):
                chunks.append(model_content)
            _collect_text_blocks(content.get("content_block"), chunks)
        patch_op = value.get("patch_op")
        if isinstance(patch_op, list):
            for patch in patch_op:
                if not isinstance(patch, dict):
                    continue
                patch_value = patch.get("patch_value")
                if isinstance(patch_value, dict):
                    _collect_text_blocks(patch_value.get("content_block"), chunks)
        for child in value.values():
            if child is not content and child is not patch_op:
                chunks.extend(_doubao_answer_chunks(child))
    elif isinstance(value, list):
        for item in value:
            chunks.extend(_doubao_answer_chunks(item))
    return chunks


def _collect_text_blocks(value: Any, chunks: list[str]) -> None:
    if not isinstance(value, list):
        return
    for block in value:
        if not isinstance(block, dict):
            continue
        if block.get("block_type") != 10000:
            continue
        text_block = (block.get("content") or {}).get("text_block") if isinstance(block.get("content"), dict) else None
        if isinstance(text_block, dict):
            text = text_block.get("text")
            if isinstance(text, str):
                chunks.append(text)


def _doubao_suggested_question_items(value: Any) -> list[str]:
    items: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "sp_v2" and isinstance(child, str):
                try:
                    payload = json.loads(child)
                except json.JSONDecodeError:
                    payload = []
                if isinstance(payload, list):
                    for item in payload:
                        if isinstance(item, dict) and isinstance(item.get("content"), str):
                            items.append(item["content"])
            else:
                items.extend(_doubao_suggested_question_items(child))
    elif isinstance(value, list):
        for item in value:
            items.extend(_doubao_suggested_question_items(item))
    return items


def _doubao_message_finished(value: Any) -> bool:
    if isinstance(value, dict):
        if value.get("event") == "SSE_REPLY_END":
            return True
        if value.get("end_type") in {1, 2, 3}:
            return True
        if value.get("is_finish") is True:
            return True
        ext = value.get("ext")
        if isinstance(ext, dict) and ext.get("is_finish") == "1":
            return True
        return any(_doubao_message_finished(child) for child in value.values())
    if isinstance(value, list):
        return any(_doubao_message_finished(item) for item in value)
    return False


def _normalize_answer_text(value: str) -> str:
    text = value.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _collect_qwen_source_records(value: Any, records: list[dict]) -> None:
    _walk_dicts(
        value,
        lambda d: any(isinstance(d.get(key), str) for key in QWEN_ORIGINAL_URL_KEYS)
        and bool(d.get("title"))
        and (
            "raw_url" in d
            or "ref_num" in d
            or "publish_time" in d
            or "sourceUrl" in d
            or "source_url" in d
            or "originalUrl" in d
            or "original_url" in d
            or "originUrl" in d
            or "origin_url" in d
            or "targetUrl" in d
            or "target_url" in d
        ),
        records,
    )


def extract_doubao_reference_cards(html_text: str) -> list[ReferenceLink]:
    return extract_links_from_page_records(extract_doubao_reference_records(html_text), "doubao")


def clean_url(raw_url: str, *, canonicalize: bool = True) -> str | None:
    url = raw_url
    for _ in range(3):  # 反复反转义，兼容 &amp;amp; 这类多层转义
        unescaped = html.unescape(url)
        if unescaped == url:
            break
        url = unescaped
    url = url.strip().strip("\"'").rstrip("。；;，,")
    if not url or url.startswith(("javascript:", "#")):
        return None
    if not url.startswith(("http://", "https://")):
        return None
    parsed = urlparse(url)
    for key in UNWRAP_KEYS:
        values = parse_qs(parsed.query).get(key)
        if values and values[0].startswith(("http://", "https://")):
            unwrapped = unquote(values[0])
            return _canonicalize_reference_url(unwrapped) if canonicalize else unwrapped
    return _canonicalize_reference_url(url) if canonicalize else url


def extract_links_from_text(text: str) -> list[ReferenceLink]:
    candidates: list[tuple[str | None, str]] = []
    candidates.extend((title.strip() or None, url) for title, url in MARKDOWN_LINK_RE.findall(text))
    candidates.extend((None, url) for url in PLAIN_URL_RE.findall(text))
    return _dedupe(candidates)


def extract_links_from_html(html: str) -> list[ReferenceLink]:
    return _dedupe(
        (record["title"] or None, record["url"])
        for record in extract_page_link_records(html)
    )


def extract_provider_links_from_html(provider: str, html_text: str) -> list[ReferenceLink]:
    if provider == "doubao":
        card_links = extract_doubao_reference_cards(html_text)
        if card_links:
            return card_links
    if provider == "qwen":
        return []
    candidates: list[tuple[str | None, str]] = []
    candidates.extend((link.title, link.raw_url) for link in extract_links_from_html(html_text))
    candidates.extend(_extract_json_url_candidates(html_text))
    key_mode = "title_url" if provider == "doubao" else "url"
    return _dedupe(
        ((title, url) for title, url in candidates if is_reference_url(url, provider)),
        key_mode=key_mode,
    )


def extract_links_from_page_records(records: list[dict[str, str]], provider: str) -> list[ReferenceLink]:
    if provider == "doubao":
        records = _sort_doubao_records(records)
        if any(_citation_number(record.get("citation") or "") is not None for record in records):
            return _links_from_doubao_citation_records(records)
    candidates = [
        (record.get("title") or None, record.get("url") or "")
        for record in records
        if is_reference_url(record.get("url") or "", provider)
    ]
    if provider == "doubao":
        return _dedupe(candidates, key_mode="title_url")
    return _dedupe(candidates)


def extract_reference_summary(text: str) -> tuple[str, int | None] | None:
    for pattern in SOURCE_SUMMARY_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        count_text = match.groupdict().get("count")
        count = int(count_text) if count_text else None
        return match.group(0), count
    return None


def extract_suggested_questions(html_text: str, answer_text: str = "") -> list[str]:
    parser = _DoubaoSuggestedQuestionParser()
    parser.feed(html_text)
    seen: set[str] = set()
    questions: list[str] = []
    for item in parser.questions:
        clean = _normalize_space(item).strip("　 ")
        if not clean or clean in seen:
            continue
        seen.add(clean)
        questions.append(clean)
    if questions:
        return questions

    for item in _extract_tail_suggested_questions(answer_text or _plain_text_from_html(html_text)):
        if item not in seen:
            seen.add(item)
            questions.append(item)
    return questions


def extract_doubao_suggested_questions(html_text: str) -> list[str]:
    return extract_suggested_questions(html_text)


def align_links_to_source_count(
    links: list[ReferenceLink],
    source_summary: tuple[str, int | None] | None,
) -> list[ReferenceLink]:
    count = source_summary[1] if source_summary else None
    if count and count < len(links):
        return links[:count]
    return links


def format_reference_links(
    links: list[ReferenceLink],
    source_summary: tuple[str, int | None] | None = None,
) -> str:
    if not links:
        if source_summary:
            return f"平台显示：{source_summary[0]}；未解析到具体来源链接"
        return "无明确参考来源链接"
    lines = []
    for index, link in enumerate(links, start=1):
        title = _display_title(link.title, link.url)
        lines.append(f"{index}. {title} - {link.url}")
    if source_summary and source_summary[1] and source_summary[1] > len(links):
        lines.append(f"平台显示：{source_summary[0]}；当前解析到 {len(links)} 条链接")
    return "\n".join(lines)


def is_reference_url(raw_url: str, provider: str | None = None) -> bool:
    url = clean_url(raw_url)
    if not url:
        return False
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    if path.endswith(STATIC_SUFFIXES):
        return False
    if provider == "deepseek" and "deepseek.com" in host:
        return False
    if any(part in host for part in NON_REFERENCE_HOST_PARTS):
        return False
    return True


def _display_title(title: str | None, url: str | None = None) -> str:
    if not title:
        return _host_title(url) or "来源"
    first_line = next((line.strip() for line in title.splitlines() if line.strip()), "")
    clean = re.sub(r"\s+", " ", first_line or title).strip()
    if not clean:
        return _host_title(url) or "来源"
    if len(clean) > 80:
        return _host_title(url) or clean[:77] + "..."
    return clean


def _host_title(url: str | None) -> str | None:
    if not url:
        return None
    host = urlparse(url).netloc.lower()
    return host.removeprefix("www.") or None


def _extract_json_url_candidates(html_text: str) -> list[tuple[str | None, str]]:
    candidates: list[tuple[str | None, str]] = []
    for raw in JSON_SCRIPT_RE.findall(html_text):
        try:
            payload = json.loads(html.unescape(raw))
        except json.JSONDecodeError:
            continue
        candidates.extend(_walk_json_for_urls(payload))
    return candidates


def _walk_json_for_urls(value: Any) -> list[tuple[str | None, str]]:
    candidates: list[tuple[str | None, str]] = []
    if isinstance(value, dict):
        title = _first_text(value, ("title", "name", "site_name", "author", "source"))
        for key in ("url", "link", "target", "pageUrl", "docUrl", "href"):
            raw_url = value.get(key)
            if isinstance(raw_url, str) and raw_url.startswith(("http://", "https://")):
                candidates.append((title, raw_url))
        for child in value.values():
            candidates.extend(_walk_json_for_urls(child))
    elif isinstance(value, list):
        for item in value:
            candidates.extend(_walk_json_for_urls(item))
    return candidates


def _first_text(value: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        item = value.get(key)
        if isinstance(item, str) and item.strip():
            return item.strip()
    return None


def _dedupe(candidates, *, key_mode: str = "url") -> list[ReferenceLink]:
    seen: set[str] = set()
    links: list[ReferenceLink] = []
    for title, raw_url in candidates:
        url = clean_url(raw_url)
        if not url:
            continue
        title_key = re.sub(r"\s+", " ", (title or "")).strip()
        key = url if key_mode == "url" else f"{title_key}\n{url}"
        if key in seen:
            continue
        seen.add(key)
        links.append(ReferenceLink(title=title, raw_url=raw_url, url=url))
    return links


def _sort_doubao_records(records: list[dict[str, str]]) -> list[dict[str, str]]:
    if not any(_citation_number(record.get("citation") or "") is not None for record in records):
        return records
    sorted_records = sorted(
        enumerate(records),
        key=lambda item: (
            _citation_number(item[1].get("citation") or "") is None,
            _citation_number(item[1].get("citation") or "") or 0,
            item[0],
        ),
    )
    return [record for _, record in sorted_records]


def _links_from_doubao_citation_records(records: list[dict[str, str]]) -> list[ReferenceLink]:
    links: list[ReferenceLink] = []
    seen_citations: set[int] = set()
    for record in records:
        raw_url = record.get("url") or ""
        if not is_reference_url(raw_url, "doubao"):
            continue
        citation = _citation_number(record.get("citation") or "")
        if citation is not None:
            if citation in seen_citations:
                continue
            seen_citations.add(citation)
        url = clean_url(raw_url, canonicalize=False)
        if not url:
            continue
        links.append(
            ReferenceLink(
                title=(record.get("title") or record.get("source") or None),
                raw_url=raw_url,
                url=url,
                snippet=(record.get("snippet") or None),
            )
        )
    return links


def _citation_number(value: str) -> int | None:
    match = re.search(r"\d+", value)
    return int(match.group(0)) if match else None


def _normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def _plain_text_from_html(value: str) -> str:
    text = re.sub(r"<(?:br|p|div|li|h\d)[^>]*>", "\n", value, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _extract_tail_suggested_questions(text: str) -> list[str]:
    lines = [_normalize_space(line) for line in text.splitlines()]
    candidates: list[str] = []
    for line in reversed([line for line in lines if line][-24:]):
        clean = line.strip("　 \"'“”‘’。；;，,")
        if not clean:
            continue
        if len(clean) > 45:
            if candidates:
                break
            continue
        if clean.startswith(("参考", "搜索", "平台显示")):
            continue
        if clean.endswith(("？", "?")):
            candidates.append(clean)
            if len(candidates) >= 3:
                break
        elif candidates:
            break
    return list(reversed(candidates)) if len(candidates) >= 2 else []


class _DoubaoSuggestedQuestionParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.questions: list[str] = []
        self._capture = False
        self._depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = (dict(attrs).get("class") or "").split()
        if not self._capture and any("suggest-list-item-title" in item for item in classes):
            self._capture = True
            self._depth = 1
            self._parts = []
            return
        if self._capture and tag.lower() not in VOID_HTML_TAGS:
            self._depth += 1

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if not self._capture:
            return
        self._depth -= 1
        if self._depth <= 0:
            self.questions.append("".join(self._parts))
            self._capture = False
            self._depth = 0
            self._parts = []


def _canonicalize_reference_url(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    match = re.fullmatch(r"/group/(\d+)/?", parsed.path)
    if host == "m.toutiao.com" and match:
        return f"https://www.toutiao.com/article/{match.group(1)}/"
    return url
