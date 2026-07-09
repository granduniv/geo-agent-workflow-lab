# 软文发布比价助手

目标：在确定媒体类型后，比较媒介骑士和 7chacha 的同媒体价格，并进入价格最优平台的发布编辑流程，停在最终提交订单 / 支付 / 发布前。

## 边界

- 媒介骑士：使用官方 `userkey` API，只读比价；创建订单仍需人工确认。
- 7chacha：没有官方 API，使用已登录 Chrome 的页面上下文读取报价、填稿、选择媒体。
- 默认不提交订单、不支付、不发布。

## 示例

```bash
cd tools/soft-publish-price-assistant
node src/index.js compare --keyword 博客园 --media-type web
node src/index.js prepare-editor --report data/reports/最近生成的报告.json
```

实际使用时不需要用户手写这些命令。用户可以直接对 Codex 说：

```text
第二周五篇文章准备发，先帮我按规划里的平台做比价。
```

本工具对应的自然语言入口：

```bash
node src/index.js natural --text "第二周五篇文章准备发"
```

它会读取默认规划文件：

```text
./samples/weekly-plan.sample.md
```

并自动展开每篇文章的优先平台 / 备用平台。

## 测试闭环

以“博客园”为媒体样例：

1. 从 7chacha 读取博客园报价。
2. 从媒介骑士读取博客园报价。
3. 输出比价和价格最优平台。
4. 打开最优平台编辑流程。
5. 填入测试文章。
6. 停在最终提交订单 / 支付 / 发布前。

公开版不包含真实任务日志、报价报告或客户内容。
