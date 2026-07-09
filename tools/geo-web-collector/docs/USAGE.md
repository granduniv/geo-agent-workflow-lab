# 使用说明

## CSV 格式

```csv
question,providers,model,network_mode
"问题文本","doubao,qwen","默认","默认"
```

`providers` 为空时使用 CLI 的 `--providers`。`network_mode` 支持「默认」和「开启联网」。

## 数据落盘

- SQLite：`runs/geo_collector.sqlite`
- JSONL：`runs/results.jsonl`
- Artifact：`runs/<provider>/job_<short_uuid>/`

每个 artifact 包含 `input.json`、`result.json`、`answer.txt`、`references.txt`、`references.json`、`copied.md`、`final.html`、`network.jsonl`、`error.txt`。默认不保存截图；如需本地证据图，设置 `GEO_COLLECTOR_SAVE_SCREENSHOTS=true` 后会写入 `final.png`。

如页面来源提取逻辑升级，可执行：

```bash
geo-collector repair-references --providers doubao,qwen,deepseek
```

它只基于本地 artifact 重建 `来源/引用` 并回填飞书，不重新向 AI 平台提问。

## 飞书补同步

默认从 SQLite 读取待同步记录：

```bash
python -m geo_collector.cli sync-feishu
```

也可以指定 JSONL：

```bash
python -m geo_collector.cli sync-feishu --from runs/results.jsonl
```

只同步某个批次（配合 `FEISHU_TABLE_ID` 环境变量可写入指定表）：

```bash
FEISHU_TABLE_ID=tblbNmIj17kz0zm8 python -m geo_collector.cli sync-feishu --batch-id mvp0-baseline-2026-06-29
```

2026-07-04：batch `mvp0-baseline-2026-06-29` 的 50 条（Ark 25 + 豆包网页 25）已回填到新表「02_MVP0_基线采集」（`tblbNmIj17kz0zm8`），不要再写入旧表 `01_豆包_基线测试`。

## 直接从飞书读取问题

你可以在同一张飞书表里维护任务。程序会读取「测试状态」为空或「待测试」、且「用户原始问法」非空的行，跑完后回填同一条记录。

推荐填写：

- `测试状态`：待测试
- `用户原始问法`：真实问题
- `AI平台`：可填豆包 / 通义千问 / 腾讯元宝 / DeepSeek；为空时使用 CLI 的 `--providers`
- `模型/模式等级`：默认
- `联网/搜索状态`：默认或已开启联网/搜索

命令：

```bash
python -m geo_collector.cli run-feishu --providers doubao --limit 3
```

同一个平台的批量任务会复用同一个浏览器窗口：整批只打开一次，任务之间只执行「新建对话」，避免每条问题都重新弹出浏览器。

## 更换飞书表

更换表时只需要改环境变量：

```bash
export FEISHU_BASE_TOKEN=你的多维表格 token
export FEISHU_TABLE_ID=你的 table id
```

然后先跑契约检查：

```bash
python -m geo_collector.cli check-feishu
```

当前表的标志位字段是 `测试任务ID`：它用于幂等去重和回填定位。新表必须至少包含 `docs/feishu_field_mapping.md` 里的自动写入字段；缺少可选字段可以运行，但会少写搜索词或证据链接。
