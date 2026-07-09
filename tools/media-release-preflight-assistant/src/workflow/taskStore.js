import path from "node:path";
import crypto from "node:crypto";
import { nowIso, writeJson } from "../config.js";
import { maskObject } from "../core/mask.js";

export function ensureTaskId(task) {
  if (task.taskId) return task.taskId;
  const hash = crypto.createHash("sha1").update(JSON.stringify({
    title: task.title,
    companyName: task.companyName,
    createdAt: nowIso()
  })).digest("hex").slice(0, 10);
  task.taskId = `mjq-${hash}`;
  return task.taskId;
}

export function saveTaskLog(taskLog) {
  const taskId = taskLog.taskId || ensureTaskId(taskLog);
  const fileName = `${taskId}.json`;
  return writeJson(path.join("data/tasks", fileName), maskObject(taskLog));
}

export function saveReport(report) {
  const taskId = report.taskId || "unknown";
  const stage = report.stage || "report";
  const fileName = `${taskId}-${stage}-${Date.now()}.json`;
  return writeJson(path.join("data/reports", fileName), maskObject(report));
}
