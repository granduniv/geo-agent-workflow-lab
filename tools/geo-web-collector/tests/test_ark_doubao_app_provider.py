import dataclasses

from geo_collector.config import Settings
from geo_collector.providers.ark_doubao_app import (
    ArkDoubaoAppProvider,
    parse_ark_doubao_app_response,
)


def _make_settings(**overrides) -> Settings:
    return dataclasses.replace(Settings(), **overrides)


def test_build_payload_with_user_location():
    settings = _make_settings(
        ark_user_location_country="中国",
        ark_user_location_region="安徽",
        ark_user_location_city="Example City",
    )
    payload = ArkDoubaoAppProvider(settings)._build_payload("测试问题")
    tool = payload["tools"][0]
    assert tool["user_location"] == {
        "type": "approximate",
        "country": "中国",
        "region": "安徽",
        "city": "Example City",
    }
    # user_location 必须在工具顶层，不能进 ai_search feature（API 会 400）
    assert "user_location" not in tool["feature"]["ai_search"]


def test_build_payload_without_user_location():
    settings = _make_settings(
        ark_user_location_country="",
        ark_user_location_region="",
        ark_user_location_city="",
    )
    payload = ArkDoubaoAppProvider(settings)._build_payload("测试问题")
    assert "user_location" not in payload["tools"][0]


def test_parse_ark_doubao_app_blocks():
    raw = {
        "output": [
            {
                "type": "doubao_app_call",
                "blocks": [
                    {
                        "type": "search",
                        "summary": "搜索 2 个关键词，参考 2 篇资料",
                        "queries": ["Example City全屋定制", "全屋定制怎么选"],
                        "results": [
                            {
                                "text_card": {
                                    "title": "Example City全屋定制参考",
                                    "sitename": "示例站",
                                    "url": "https://example.com/a",
                                }
                            },
                            {
                                "text_card": {
                                    "title": "全屋定制攻略",
                                    "sitename": "示例站 2",
                                    "url": "https://example.com/b",
                                }
                            },
                        ],
                    },
                    {"type": "output_text", "text": "答案正文"},
                ],
            }
        ],
        "usage": {"tool_usage_details": {"doubao_app": {"ai_search": 1}}},
    }

    parsed = parse_ark_doubao_app_response(raw)

    assert parsed["answer"] == "答案正文"
    assert parsed["queries"] == ["Example City全屋定制", "全屋定制怎么选"]
    assert len(parsed["reference_links"]) == 2
    assert parsed["reference_links"][0].url == "https://example.com/a"
    assert parsed["artifact"]["tool_usage"]["doubao_app"]["ai_search"] == 1
