# geo-web-collector

用于批量向 AI 网页端真实提问，采集回答、来源链接和 artifact，并可选写入飞书多维表格。

## 安装

```bash
cd tools/geo-web-collector
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
```

## 常用命令

```bash
python -m geo_collector.cli ask --provider stub --question "什么是 GEO？" --no-feishu
python -m geo_collector.cli run --input data/questions.example.csv --providers stub --no-feishu
python -m geo_collector.cli run-feishu --providers doubao --limit 3
python -m geo_collector.cli check-feishu
python -m geo_collector.cli sync-feishu
python -m geo_collector.cli retry-failed
python -m geo_collector.cli resume --provider doubao
```

真实平台登录：

```bash
python -m geo_collector.cli login --provider doubao
python -m geo_collector.cli login --provider qwen
python -m geo_collector.cli login --provider yuanbao
python -m geo_collector.cli login --provider deepseek
```

公开版不包含真实浏览器 profile、运行结果、客户数据或飞书 token。真实平台采集前请复制 `.env.example` 为 `.env` 并自行配置环境变量。
