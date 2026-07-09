import { readJson, writeJson } from "../config.js";
import { prepareQichachaEditor } from "../platforms/qichacha.js";
import { openMjqishiSelection } from "../platforms/mjqishiEditor.js";

export async function prepareBestEditor({ reportPath }) {
  const report = readJson(reportPath);
  if (!report.best) throw new Error("报告中没有推荐媒体。");
  const title = "博客园软文发布流程测试稿请勿提交";
  const content = "<p>这是一篇用于测试软文发布比价助手的测试文章。</p><p>当前只验证编辑、选媒和发布前停止，不提交订单、不支付、不发布。</p>";
  let result;
  if (report.best.platform === "qichacha") {
    result = await prepareQichachaEditor({ media: report.best, title, content });
  } else {
    result = await openMjqishiSelection({ keyword: report.keyword });
  }
  const task = {
    reportPath,
    platform: report.best.platform,
    media: report.best,
    title,
    content,
    preparedAt: new Date().toISOString(),
    result
  };
  const taskPath = writeJson(`data/tasks/prepare-${report.keyword}-${Date.now()}.json`, task);
  return { task, taskPath };
}

