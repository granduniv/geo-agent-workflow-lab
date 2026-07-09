from __future__ import annotations

from geo_collector.providers.doubao_web import DoubaoWebProvider


class YuanbaoWebProvider(DoubaoWebProvider):
    provider_id = "yuanbao"
    app_name = "腾讯元宝"
    start_url = "https://yuanbao.tencent.com/chat/"
