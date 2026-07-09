from geo_collector.providers.doubao_web import extract_doubao_search_keywords
from geo_collector.providers.doubao_web import DoubaoWebProvider


def test_extract_doubao_search_keywords():
    text = "为你搜索 2 条相关结果：GEO 服务商，本地 SEO"

    assert extract_doubao_search_keywords(text) == ["GEO", "服务商", "本地", "SEO"]


def test_is_conversation_url(tmp_path):
    provider = DoubaoWebProvider(_settings(tmp_path))
    provider.page = type("Page", (), {"url": "https://www.doubao.com/chat/abc123"})()

    assert provider._is_conversation_url() is True


def test_root_chat_url_is_not_conversation(tmp_path):
    provider = DoubaoWebProvider(_settings(tmp_path))
    provider.page = type("Page", (), {"url": "https://www.doubao.com/chat/"})()

    assert provider._is_conversation_url() is False


def _settings(tmp_path):
    class Settings:
        profiles_dir = tmp_path / "profiles"

    return Settings()
