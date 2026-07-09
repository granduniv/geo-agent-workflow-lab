from __future__ import annotations

from geo_collector.extractors.link_extractor import extract_qwen_references_from_api
from geo_collector.providers.doubao_web import DoubaoWebProvider


class QwenWebProvider(DoubaoWebProvider):
    provider_id = "qwen"
    app_name = "通义千问"
    start_url = "https://www.tongyi.com/qianwen/"
    completion_url_patterns = ["chat2.qianwen.com/api/v2/chat"]

    def _parse_network_references(self, body_text: str) -> list:
        return extract_qwen_references_from_api(body_text)

    async def last_answer_locator(self):
        return self.page.locator("#qianwen-main-area")

    async def extract_answer_text(self, question: str, fallback_text: str) -> str:
        text = await self.page.evaluate(
            """
            (question) => {
              const root = document.querySelector("#qianwen-main-area") || document.body;
              const blocked = [
                "向千问提问",
                "你好，我是千问",
                "API 服务",
                "下载电脑端",
                "继续使用即表示",
                "登录可同步历史对话",
                "最近对话",
                "任务助理",
                "PPT创作"
              ];
              const nodes = Array.from(root.querySelectorAll("article, section, div, p, li"));
              const candidates = [];
              for (const node of nodes) {
                const rect = node.getBoundingClientRect();
                if (rect.width < 80 || rect.height < 20) continue;
                let text = (node.innerText || "").replace(/\\uFEFF/g, "").trim();
                text = text.replace(/\\n{3,}/g, "\\n\\n");
                if (text.length < 80) continue;
                if (blocked.some((item) => text.includes(item))) continue;
                const sameTextChild = Array.from(node.children || []).some(
                  (child) => (child.innerText || "").trim() === text
                );
                if (sameTextChild) continue;
                const score = text.length + (text.includes("总结") ? 200 : 0) + (text.includes(question) ? -200 : 0);
                candidates.push({ text, score });
              }
              candidates.sort((a, b) => b.score - a.score);
              return candidates[0]?.text || "";
            }
            """,
            question,
        )
        return text.strip() or fallback_text
