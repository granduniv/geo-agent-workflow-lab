from datetime import datetime
from zoneinfo import ZoneInfo

from geo_collector.models import CollectedResult
from geo_collector.writers.feishu_cli_writer import FeishuCliWriter


class DummySettings:
    feishu_cli_bin = "missing-lark-cli"
    feishu_base_token = "base"
    feishu_table_id = "table"


def test_build_payload_matches_real_table_fields():
    writer = FeishuCliWriter(DummySettings())
    result = CollectedResult(
        job_id="job-1",
        question_time=datetime(2026, 5, 28, 1, 2, tzinfo=ZoneInfo("Asia/Shanghai")),
        app_name="豆包",
        provider="doubao",
        model="默认",
        network_mode="默认",
        account_status="已登录",
        question="什么是 GEO？",
        answer="答案",
        reference_links_text="无明确参考来源链接",
        search_keywords=["GEO"],
        search_keywords_count=1,
        suggested_questions=["延伸问题 A", "延伸问题 B"],
    )

    payload = writer.build_payload(result)

    assert payload["测试日期"] == "2026-05-28 01:02:00"
    assert payload["测试状态"] == "已测试"
    assert payload["测试任务ID"] == "job-1"
    assert payload["AI平台"] == "豆包"
    assert payload["搜索的关键词数量"] == 1
    assert "搜索的关键词内容" not in payload
    assert payload["延伸问题"] == "延伸问题 A\n延伸问题 B"


def test_keyword_count_is_provider_agnostic_without_keyword_content():
    writer = FeishuCliWriter(DummySettings())
    result = CollectedResult(
        job_id="job-1",
        question_time=datetime(2026, 5, 28, 1, 2, tzinfo=ZoneInfo("Asia/Shanghai")),
        app_name="通义千问",
        provider="qwen",
        question="问题",
        answer="答案",
        search_keywords=["不应写入"],
        search_keywords_count=2,
    )

    payload = writer.build_payload(result)

    assert payload["搜索的关键词数量"] == 2
    assert "搜索的关键词内容" not in payload


def test_long_answer_truncated():
    writer = FeishuCliWriter(DummySettings())
    result = CollectedResult(
        job_id="job-1",
        question_time=datetime(2026, 5, 28, 1, 2, tzinfo=ZoneInfo("Asia/Shanghai")),
        app_name="豆包",
        provider="doubao",
        question="问题",
        answer="a" * 50010,
    )

    payload = writer.build_payload(result)

    assert len(payload["答案文本"]) > 50000
    assert "已截断" in payload["答案文本"]
