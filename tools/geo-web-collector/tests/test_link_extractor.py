from pathlib import Path

import pytest

from geo_collector.extractors.link_extractor import (
    align_links_to_source_count,
    clean_url,
    doubao_completion_has_finished_answer,
    extract_doubao_answer_from_completion,
    extract_doubao_reference_cards,
    extract_doubao_suggested_questions,
    extract_doubao_suggested_questions_from_completion,
    extract_suggested_questions,
    extract_doubao_references_from_completion,
    extract_links_from_page_records,
    extract_provider_links_from_html,
    extract_qwen_references_from_api,
    extract_reference_summary,
    extract_links_from_html,
    extract_links_from_text,
    format_reference_links,
)


def test_extract_markdown_and_plain_links_dedupes():
    text = "[示例](https://example.com/a) https://example.com/a https://openai.com"

    links = extract_links_from_text(text)

    assert [link.url for link in links] == ["https://example.com/a", "https://openai.com"]
    assert links[0].title == "示例"


def test_extract_html_links():
    links = extract_links_from_html('<a href="https://example.com">来源标题</a>')

    assert links[0].title == "来源标题"
    assert links[0].url == "https://example.com"


def test_clean_url_unwraps_redirect():
    url = clean_url("https://jump.example.com/?target=https%3A%2F%2Freal.example.com%2Fx")

    assert url == "https://real.example.com/x"


def test_clean_url_canonicalizes_toutiao_mobile_group_links():
    url = clean_url("http://m.toutiao.com/group/7643611179100733992/")

    assert url == "https://www.toutiao.com/article/7643611179100733992/"


def test_clean_url_can_keep_original_url():
    url = clean_url("http://m.toutiao.com/group/7643611179100733992/", canonicalize=False)

    assert url == "http://m.toutiao.com/group/7643611179100733992/"


def test_format_no_links():
    assert format_reference_links([]) == "无明确参考来源链接"


def test_format_no_links_with_source_summary():
    summary = extract_reference_summary("搜索 2 个关键词，参考 18 篇资料")

    assert format_reference_links([], summary) == "平台显示：搜索 2 个关键词，参考 18 篇资料；未解析到具体来源链接"


def test_qwen_json_card_sources_are_not_treated_as_original_sources():
    html = """
    <script type="application/json">
    {"originalData":{"content":{"list":[{"title":"全屋定制板材怎么选？","url":"https://page.sm.cn/blm/node-page-new-995/index?id=1"},{"title":"图","url":"https://s2.zimgs.cn/ims?x=1"}]}}}
    </script>
    """

    links = extract_provider_links_from_html("qwen", html)

    assert links == []


def test_align_links_to_source_count_caps_extra_candidates():
    html = """
    <a href="https://example.com/1">一</a>
    <a href="https://example.com/2">二</a>
    <a href="https://example.com/3">三</a>
    """
    links = extract_links_from_html(html)
    summary = extract_reference_summary("2 篇来源")

    assert [link.url for link in align_links_to_source_count(links, summary)] == [
        "https://example.com/1",
        "https://example.com/2",
    ]


def test_long_titles_fall_back_to_host():
    text = "x" * 120
    links = extract_links_from_html(f'<a href="https://example.com/a">{text}</a>')

    assert format_reference_links(links) == "1. example.com - https://example.com/a"


def test_doubao_keeps_source_items_with_same_url():
    records = [
        {"title": "来源 A", "url": "https://example.com/a"},
        {"title": "来源 B", "url": "https://example.com/a"},
    ]

    links = extract_links_from_page_records(records, "doubao")

    assert [link.title for link in links] == ["来源 A", "来源 B"]


def test_doubao_reference_cards_sort_by_citation_number():
    html = """
    <a class="search-lIUYwC" href="https://example.com/b">
      <div class="search-item-title-x">第二条</div>
      <span class="footer-title-x">示例</span><span class="footer-citation-x">2</span>
    </a>
    <a class="search-lIUYwC" href="https://example.com/a">
      <div class="search-item-title-x">第一条</div>
      <span class="footer-title-x">示例</span><span class="footer-citation-x">1</span>
    </a>
    """

    links = extract_doubao_reference_cards(html)

    assert [link.title for link in links] == ["第一条", "第二条"]
    assert [link.url for link in links] == ["https://example.com/a", "https://example.com/b"]


def test_doubao_saved_reference_panel_uses_card_titles_and_citations():
    html_path = Path("runs/doubao/job_f8e16927/sources_expanded.html")
    if not html_path.exists():
        pytest.skip("saved Doubao fixture is not included in the public repository")
    links = extract_doubao_reference_cards(html_path.read_text(encoding="utf-8"))

    assert len(links) == 18
    assert links[0].url == "http://m.toutiao.com/group/7643611179100733992/"
    assert links[12].title == "Example City装修选新西兰松实木柜体板?环保稳定还省钱_本木源实木"
    assert links[12].url == "http://m.toutiao.com/group/7643611179100733992/"
    assert links[14].url == "https://m.suofeiya.com/gonglue/24148.html"
    assert links[16].url == "https://m.to8to.com/yezhu/z358948.html"
    assert links[17].url == "https://www.echinagov.com/news/guotao/Article-DeThyGHR-359.html"


def test_doubao_saved_page_extracts_suggested_questions():
    html_path = Path("runs/doubao/job_f8e16927/final.html")
    if not html_path.exists():
        pytest.skip("saved Doubao fixture is not included in the public repository")

    questions = extract_doubao_suggested_questions(html_path.read_text(encoding="utf-8"))

    assert questions == [
        "颗粒板和欧松板有什么区别？",
        "禾香板的价格大概是多少？",
        "推荐一些当地知名的全屋定制品牌",
    ]


def test_extract_suggested_questions_from_answer_tail():
    answer = """
    这是回答正文。
    8篇来源
    合同里怎么写能避免后期纠纷？
    全屋定制一般分哪几个阶段付款？
    怎么辨别商家说的环保等级是真是假？
    """

    questions = extract_suggested_questions("", answer)

    assert questions == [
        "合同里怎么写能避免后期纠纷？",
        "全屋定制一般分哪几个阶段付款？",
        "怎么辨别商家说的环保等级是真是假？",
    ]


def test_single_answer_heading_is_not_suggested_question():
    answer = "正文内容\n1. 硬核数据对比：E0 和 ENF 差在哪？\n后续解释"

    assert extract_suggested_questions("", answer) == []


def test_other_providers_dedupe_same_url():
    records = [
        {"title": "来源 A", "url": "https://example.com/a"},
        {"title": "来源 B", "url": "https://example.com/a"},
    ]

    links = extract_links_from_page_records(records, "deepseek")

    assert [link.url for link in links] == ["https://example.com/a"]


def _doubao_sse(*objs: str) -> str:
    return "\n".join(f"event: STREAM_CHUNK\ndata: {obj}\n" for obj in objs)


def test_doubao_completion_sorts_by_index_and_keeps_duplicate_urls():
    body = _doubao_sse(
        '{"refs":[{"index":2,"doc_id":"d2","title":"来源二","url":"https://b.com/2","sitename":"B","summary":"摘要二"}]}',
        '{"refs":[{"index":1,"doc_id":"d1","title":"来源一","url":"https://a.com/1","summary":"摘要一"}]}',
        # 同一 URL 在不同 index 下重复出现，应保留（与网页端「参考 N 篇」逐条一致）
        '{"refs":[{"index":3,"doc_id":"d1b","title":"来源一","url":"https://a.com/1"}]}',
        # 同一 index 在另一事件里再次出现，应按 index 去重
        '{"refs":[{"index":1,"doc_id":"d1","title":"来源一","url":"https://a.com/1"}]}',
    )

    links = extract_doubao_references_from_completion(body)

    assert [l.url for l in links] == ["https://a.com/1", "https://b.com/2", "https://a.com/1"]
    assert links[0].title == "来源一"
    assert links[1].snippet == "摘要二"


def test_doubao_completion_recovers_latin1_mojibake_titles():
    # 模拟存档乱码：UTF-8 文本被按 latin-1 解码
    obj = '{"refs":[{"index":1,"doc_id":"d1","title":"Example City","url":"https://a.com/1"}]}'
    mojibake = _doubao_sse(obj).encode("utf-8").decode("latin-1")

    links = extract_doubao_references_from_completion(mojibake)

    assert links[0].title == "Example City"


def test_doubao_completion_recovers_cp1252_mojibake_titles():
    # 真实场景：CDP/浏览器把 UTF-8 响应按 cp1252 解码（0x85 → … 这类 >0xFF 映射）
    obj = '{"refs":[{"index":1,"doc_id":"d1","title":"全屋定制","url":"https://a.com/1"}]}'
    mojibake = _doubao_sse(obj).encode("utf-8").decode("cp1252")

    links = extract_doubao_references_from_completion(mojibake)

    assert links[0].title == "全屋定制"


def test_doubao_completion_empty_when_no_references():
    body = _doubao_sse('{"content":{"text":"纯知识回答，无联网来源"}}')

    assert extract_doubao_references_from_completion(body) == []


def test_doubao_completion_extracts_answer_chunks_and_suggestions():
    body = _doubao_sse(
        '{"content":{"content_block":[{"block_type":10000,"content":{"text_block":{"text":"奶油风"}}}]}}',
        '{"patch_op":[{"patch_value":{"content_block":[{"block_type":10000,"content":{"text_block":{"text":"适合大平层"}}}]}}]}',
        '{"text":"，也适合普通住宅"}',
        '{"patch_op":[{"patch_value":{"ext":{"sp_v2":"[{\\"content\\":\\"价格大概是多少？\\"},{\\"content\\":\\"软装怎么搭配？\\"}]"}}}]}',
        '{"end_type":3}',
    )

    assert extract_doubao_answer_from_completion(body) == "奶油风适合大平层，也适合普通住宅"
    assert doubao_completion_has_finished_answer(body)
    assert extract_doubao_suggested_questions_from_completion(body) == [
        "价格大概是多少？",
        "软装怎么搭配？",
    ]


def test_qwen_api_ignores_page_sm_cn_cards():
    body = (
        "event: message\n"
        'data: {"card":{"content":{"list":['
        '{"title":"板材区别","url":"https://page.sm.cn/x?h=iknow.quark.cn&amp;amp;id=28_aaa"},'
        '{"title":"环保等级","url":"https://page.sm.cn/x?h=iknow.quark.cn&amp;amp;id=28_bbb"}'
        "]}}}\n"
    )

    links = extract_qwen_references_from_api(body)

    assert links == []


def test_qwen_api_extracts_explicit_original_source_urls():
    body = (
        "event: message\n"
        'data: {"card":{"content":{"list":['
        '{"title":"板材区别","url":"https://page.sm.cn/x?id=1","sourceUrl":"https://example.com/a?x=1&amp;amp;y=2"},'
        '{"title":"环保等级","url":"https://page.sm.cn/x?id=2","originalUrl":"https://example.org/b"}'
        "]}}}\n"
    )

    links = extract_qwen_references_from_api(body)

    assert [l.title for l in links] == ["板材区别", "环保等级"]
    assert links[0].url == "https://example.com/a?x=1&y=2"


def test_qwen_history_msg_list_extracts_meta_sources():
    body = """
    {
      "data": {
        "list": [{
          "response_messages": [{
            "meta_data": {
              "sources": [{
                "content": {"list": [
                  {"title": "网页来源", "url": "https://example.com/a", "raw_url": "https://example.com/a"},
                  {"title": "千问卡片", "url": "https://page.sm.cn/blm/node-page-new-995/index?id=1", "raw_url": "https://page.sm.cn/blm/node-page-new-995/index?id=1"}
                ]}
              }]
            }
          }]
        }]
      }
    }
    """

    links = extract_qwen_references_from_api(body)

    assert [l.title for l in links] == ["网页来源"]
    assert [l.url for l in links] == ["https://example.com/a"]
