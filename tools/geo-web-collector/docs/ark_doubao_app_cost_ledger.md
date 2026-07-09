# Ark doubao_app 成本账本

| 日期 | 批次 | 模型 | 实际 API 调用次数 | 有效题数 | 单题成本口径 | 备注 |
|---|---|---|---:|---:|---:|---|
| 2026-06-28 | `ark_doubao_app_probe` | `doubao-seed-2-0-lite-260428` | 1 | 1 | 0.2 元 / 题 | 字段路径探测；保存 `runs/ark_doubao_app_probe/raw_response.json`。 |
| 2026-06-28 | `step2a-smoke` | `doubao-seed-2-0-lite-260428` | 1 | 1 | 0.2 元 / 题 | Provider 主链路实测；重复运行命中 job 短路，未新增 API 调用。 |

当前配置：

```text
ARK_DOUBAO_APP_COST_CNY_PER_QUESTION=0.2
```
