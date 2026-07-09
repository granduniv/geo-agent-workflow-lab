import { nowIso } from "../config.js";
import { validateBudget, validateSelectedMedia } from "./media.js";
import { checkLinks } from "../checks/linkCheck.js";

export async function verifyPreRelease(taskLog) {
  const failures = [];
  const warnings = [];
  const selectedMedia = taskLog.selectedMedia || [];

  if (!taskLog.autoId) failures.push("尚未生成 autoId，不能作为发布前验收。");
  if (!taskLog.orderCheck?.ok) failures.push("缺少成功的 allInfo / releaseList 订单反查校验。");
  if (!taskLog.title) failures.push("标题为空。");
  if (!taskLog.content) failures.push("正文为空。");

  const mediaResult = validateSelectedMedia(selectedMedia, taskLog.mediaCount || taskLog.targetMediaCount);
  failures.push(...mediaResult.failures);

  const budgetResult = validateBudget(taskLog.totalPrice || 0, taskLog.budget);
  if (!budgetResult.ok) failures.push(budgetResult.message);

  for (const image of taskLog.images || []) {
    if (!image.suggestedName) failures.push(`图片缺少建议名称：${image.localFile || "未知图片"}。`);
    if (image.uploaded && !image.confirmedName) failures.push(`已上传图片缺少确认名称：${image.localFile || "未知图片"}。`);
  }

  return buildResult({
    taskLog,
    stage: "pre-release",
    failures,
    warnings,
    nextAction: failures.length ? "进入 blocked，修复失败项后再继续。" : "可以停在 payRelease 前等待人工批准。"
  });
}

export async function verifyPostRelease(taskLog) {
  const failures = [];
  const warnings = [];
  const rows = taskLog.releaseRows || [];

  if (!taskLog.autoId) failures.push("缺少 autoId。");
  if (!rows.length) warnings.push("尚未读取到发布结果明细。");

  for (const row of rows) {
    if (!row.mediaId) failures.push("发布结果中存在缺少媒体 ID 的记录。");
    if (!row.mediaName) failures.push("发布结果中存在缺少媒体名称的记录。");
    if (!row.status) warnings.push(`媒体 ${row.mediaName || row.mediaId} 缺少状态。`);
    if (row.link) {
      const [result] = await checkLinks([row.link]);
      if (!result.ok) warnings.push(`发布链接暂不可访问：${row.link}。`);
    } else {
      warnings.push(`媒体 ${row.mediaName || row.mediaId} 暂未出链接，标记待回填。`);
    }
  }

  return buildResult({
    taskLog,
    stage: "post-release",
    failures,
    warnings,
    nextAction: failures.length ? "修复发布结果记录。" : "生成延迟可见性检查计划。"
  });
}

export function buildVisibilitySchedule(taskLog) {
  const days = [1, 3, 7, 14, 30];
  const base = new Date();
  return days.map((day) => {
    const dueAt = new Date(base.getTime() + day * 24 * 60 * 60 * 1000);
    return {
      uniqueKey: `${taskLog.autoId || taskLog.taskId}-visibility-${day}d`,
      dueAt: dueAt.toISOString(),
      channel: "百度收录 / AI 搜索可见性",
      queries: [
        taskLog.title,
        `${taskLog.companyName || ""} ${taskLog.filters?.keyword || taskLog.keyword || ""}`.trim(),
        taskLog.autoId ? String(taskLog.autoId) : ""
      ].filter(Boolean)
    };
  });
}

function buildResult({ taskLog, stage, failures, warnings, nextAction }) {
  return {
    taskId: taskLog.taskId,
    autoId: taskLog.autoId || "",
    stage,
    checkedAt: nowIso(),
    result: failures.length ? "fail" : warnings.length ? "warn" : "pass",
    failures,
    warnings,
    visibilitySchedule: stage === "post-release" ? buildVisibilitySchedule(taskLog) : [],
    nextAction
  };
}
