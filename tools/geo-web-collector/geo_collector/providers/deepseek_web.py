from __future__ import annotations

from geo_collector.providers.doubao_web import DoubaoWebProvider


class DeepSeekWebProvider(DoubaoWebProvider):
    provider_id = "deepseek"
    app_name = "DeepSeek"
    start_url = "https://chat.deepseek.com/"
