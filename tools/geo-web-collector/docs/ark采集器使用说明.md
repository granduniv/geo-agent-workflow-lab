# Ark doubao_app 采集器使用说明

## 配置

在 `geo-web-collector/.env` 写入本地环境变量，密钥不要写入代码、文档或聊天：

```bash
ARK_API_KEY=...
ARK_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
ARK_DOUBAO_APP_MODEL=doubao-seed-2-0-lite-260428
ARK_DOUBAO_APP_COST_CNY_PER_QUESTION=0.2
# 联网搜索定位（决策 D54）
ARK_USER_LOCATION_COUNTRY=中国
ARK_USER_LOCATION_REGION=安徽
ARK_USER_LOCATION_CITY=Example City
```

`ARK_API_KEY` 只从环境变量读取。程序会自动加载仓库根目录的 `.env` 到当前进程环境。

## 联网搜索定位（user_location，决策 D54）

- 三个 `ARK_USER_LOCATION_*` 变量控制 `doubao_app` 工具顶层的 `user_location`（`{"type": "approximate", "country": ..., "region": ..., "city": ...}`），只写入非空项。注意：该字段必须放在工具顶层，放进 `ai_search` feature 内会被 API 以 400 拒绝（2026-07-04 实测）。
- 优先级：`.env` / 环境变量 > 代码默认值。代码默认值为空 = 请求体不传 `user_location`，定位由 Ark 侧自行判定（通常按出口 IP）。目前 CSV / 飞书行没有逐行定位字段，如需逐行定位需另行扩展。
- 本项目 `.env` 已设为客户目标地区：中国 / 安徽 / Example City。
- **偏置提示：2026-06-29 的 mvp0 批次 25 条 Ark 样本是杭州定位下采集的，对地域类问题存在偏置，Step 8 重采将统一为客户所在地定位。**

## 运行

从飞书读取待测试问题并回填同一行：

```bash
python -m geo_collector.cli run-feishu --providers ark_doubao_app --limit 10
```

本地单题验证且不回写飞书：

```bash
python -m geo_collector.cli ask \
  --provider ark_doubao_app \
  --question "2026 年Example City全屋定制怎么选？" \
  --no-feishu
```

如果当前 `.venv` 失效，可用任意 Python 3.11+ 且安装了 `pyproject.toml` 依赖的环境运行。

## 字段映射

| 采集结果 | 来源路径 | 写入 |
|---|---|---|
| 答案文本 | `output[].blocks[type=output_text].text` | `答案文本` |
| 搜索关键词 | `output[].blocks[type=search].queries` | artifact；数量写 `搜索的关键词数量` |
| 参考链接 | `output[].blocks[type=search].results[].text_card` | `来源/引用` |
| 搜索触发 | `usage.tool_usage_details.doubao_app.ai_search` | artifact |
| 采集来源 | 固定 `ark_doubao_app.ai_search` | 本地结果与后续可选字段 |

真实响应样例已保存到：

```text
runs/ark_doubao_app_probe/raw_response.json
```

## 幂等键

任务唯一键已改为包含：

```text
question_id + channel + sample_round + batch_id + model + network_mode
```

默认 `channel=provider`。飞书任务默认用 `record_id` 做 `question_id`；CSV 可提供 `question_id`、`sample_round`、`batch_id` 列。

## 产物

每个 job 会写入：

```text
runs/ark_doubao_app/job_<short_id>/
  input.json
  ark_request.json
  raw_response.json
  ark_parsed.json
  result.json
  answer.txt
  references.json
  references.txt
```

## 验证记录

2026-06-28 实测 1 题：

- 模型：`doubao-seed-2-0-lite-260428`
- 触发：`doubao_app.ai_search=1`
- 解析：答案文本 920 字，搜索词 3 个，参考链接 17 条
- 重复运行：同一 `question_id/channel/sample_round/batch_id` 返回同一 `job_id`，未重复请求

2026-07-04 实测 1 题（user_location 参数化，决策 D54）：

- `user_location`（中国/安徽/Example City）放工具顶层：HTTP 200，`ai_search` 正常触发
- 放 `ai_search` feature 内：HTTP 400 `unknown field "user_location"`，已按顶层实现
