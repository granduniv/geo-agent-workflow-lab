from __future__ import annotations

from geo_collector.config import Settings
from geo_collector.providers.base import WebProvider
from geo_collector.providers.ark_doubao_app import ArkDoubaoAppProvider
from geo_collector.providers.deepseek_web import DeepSeekWebProvider
from geo_collector.providers.doubao_web import DoubaoWebProvider
from geo_collector.providers.qwen_web import QwenWebProvider
from geo_collector.providers.stub import StubProvider
from geo_collector.providers.yuanbao_web import YuanbaoWebProvider


PROVIDER_CLASSES = {
    "stub": StubProvider,
    "ark_doubao_app": ArkDoubaoAppProvider,
    "doubao": DoubaoWebProvider,
    "qwen": QwenWebProvider,
    "yuanbao": YuanbaoWebProvider,
    "deepseek": DeepSeekWebProvider,
}

APP_NAMES = {
    "stub": "Stub",
    "ark_doubao_app": "豆包",
    "doubao": "豆包",
    "qwen": "通义千问",
    "yuanbao": "腾讯元宝",
    "deepseek": "DeepSeek",
}


def create_provider(provider_id: str, settings: Settings) -> WebProvider:
    provider_id = provider_id.strip()
    provider_cls = PROVIDER_CLASSES.get(provider_id)
    if not provider_cls:
        raise ValueError(f"不支持的平台：{provider_id}")
    try:
        return provider_cls(settings)  # type: ignore[call-arg]
    except TypeError:
        return provider_cls()  # type: ignore[call-arg]
