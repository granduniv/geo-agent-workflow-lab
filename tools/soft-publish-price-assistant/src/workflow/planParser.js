import fs from "node:fs";
import path from "node:path";
import { rootDir } from "../config.js";

export const defaultPlanPath = path.join(
  rootDir,
  "samples/weekly-plan.sample.md"
);

export function parseWeeklyPlan(planPath = defaultPlanPath) {
  const text = fs.readFileSync(planPath, "utf8");
  const topics = parseTableAfterHeading(text, "第二周 5 个主题和 5 个母题");
  const distribution = parseTableAfterHeading(text, "平台分发建议");
  const topicMap = new Map(topics.map((row) => [row["文章 ID"], row]));
  return distribution.map((row) => {
    const articleId = row["文章 ID"];
    const topic = topicMap.get(articleId) || {};
    return {
      articleId,
      theme: topic["主题"] || "",
      title: topic["母题"] || "",
      priorityPlatforms: splitPlatforms(row["优先平台"]),
      backupPlatforms: splitPlatforms(row["备用平台"])
    };
  });
}

export function extractArticleIds(text) {
  const ids = String(text).match(/ART\d{3}/g);
  return ids ? [...new Set(ids)] : [];
}

function parseTableAfterHeading(text, heading) {
  const index = text.indexOf(`## ${heading}`);
  if (index === -1) return [];
  const rest = text.slice(index).split(/\n## /)[0];
  const lines = rest.split(/\r?\n/).filter((line) => line.trim().startsWith("|"));
  if (lines.length < 3) return [];
  const headers = splitRow(lines[0]);
  return lines.slice(2).map((line) => {
    const cells = splitRow(line);
    return Object.fromEntries(headers.map((header, index) => [header, cells[index] || ""]));
  });
}

function splitRow(line) {
  return line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim());
}

function splitPlatforms(value = "") {
  return value
    .split(/[、，,]/)
    .flatMap((part) => part.split(/\s+\/\s+/))
    .map(cleanPlatform)
    .filter(Boolean);
}

function cleanPlatform(value) {
  return value
    .replace(/^第三方/, "")
    .replace(/账号$/g, "")
    .replace(/门店页$/g, "")
    .replace(/店铺页$/g, "")
    .trim();
}
