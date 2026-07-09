# 媒介骑士浏览器助手

这是一个 API + 浏览器混合的媒体发布前检查工具。它优先走平台开放 API，缺口环节生成浏览器复核清单；所有支付、发布、下单动作默认禁止自动执行。

## 安全边界

- 密钥只从环境变量读取，不写入代码、样例、日志、报告。
- 默认不会调用 `payRelease`。
- 生成待确认订单和创建稿件必须显式传入批准参数。
- `payRelease` 必须使用独立命令，并传入批准短语 `PAY_RELEASE_APPROVED`。
- 所有报告会自动脱敏。

## 配置

```bash
cd tools/media-release-preflight-assistant
cp .env.example .env.local
# 手动把本地密钥写入 .env.local，或直接在 shell 中 export 环境变量
```

也可以让工具生成 `.env.local`：

```bash
node src/index.js setup
```

配置只需要做一次。后续命令会自动读取 `.env.local`，不需要每次再输入 `source`。不要把密钥作为命令参数传入，避免进入 shell 历史。

## 常用命令

检查本地环境：

```bash
npm run doctor
```

一键跑只读验证：

```bash
node src/index.js smoke
```

解析自然语言任务：

```bash
node src/index.js parse --text "用平台发这篇稿，企业名是 Example Co，预算 3000，选 8 个广东家装媒体，停在发布前。"
```

生成确认单，默认用样例候选媒体做干跑：

```bash
node src/index.js prepare --task samples/task.sample.json --dry-run
```

真实查询媒体并生成发布前确认单：

```bash
node src/index.js prepare --task samples/task.sample.json --live
```

生成待确认订单并创建稿件，但不发布：

```bash
node src/index.js create-order --task samples/task.sample.json --allow-create-order
```

发布前验收：

```bash
node src/index.js verify --task-log data/tasks/你的任务日志.json --stage pre-release
```

最终发布必须单独执行：

```bash
node src/index.js release --auto-id AUTO_ID --requirements 0 --approval PAY_RELEASE_APPROVED
```

## 目录

```text
src/api/          官方 API 封装
src/workflow/     任务解析、选媒、确认单、状态机
src/browser/      浏览器兜底清单
src/validators/   预算、发布前、发布后验收
src/checks/       链接可访问性检查
configs/          选媒规则和图片备注类型
data/             本地任务日志和报告，已忽略提交
samples/          示例任务
```

公开版不包含真实密钥、订单、发布记录或客户稿件。
