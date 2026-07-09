#!/usr/bin/env node
import { compareMedia } from "./workflow/compare.js";
import { prepareBestEditor } from "./workflow/prepareEditor.js";
import { naturalRun } from "./workflow/natural.js";
import { comparePlan } from "./workflow/planCompare.js";

const args = process.argv.slice(2);
const command = args[0] || "help";

main().catch((error) => {
  console.error(JSON.stringify({ ok: false, message: error.message }, null, 2));
  process.exit(1);
});

async function main() {
  if (command === "help") return help();
  if (command === "compare") {
    const keyword = option("--keyword", "博客园");
    const mediaType = option("--media-type", "web");
    return print(await compareMedia({ keyword, mediaType }));
  }
  if (command === "prepare-editor") {
    const reportPath = option("--report");
    if (!reportPath) throw new Error("缺少 --report。");
    return print(await prepareBestEditor({ reportPath }));
  }
  if (command === "plan-compare") {
    return print(await comparePlan({
      planPath: option("--plan"),
      articleId: option("--article", "")
    }));
  }
  if (command === "natural") {
    const text = option("--text");
    if (!text) throw new Error("缺少 --text。");
    return print(await naturalRun({ text }));
  }
  throw new Error(`未知命令：${command}`);
}

function option(name, fallback = "") {
  const index = args.indexOf(name);
  return index >= 0 ? args[index + 1] || fallback : fallback;
}

function print(data) {
  console.log(JSON.stringify(data, null, 2));
}

function help() {
  console.log(`软文发布比价助手

命令：
  compare --keyword 博客园 --media-type web
  prepare-editor --report data/reports/xxx.json
  plan-compare --plan /path/to/规划.md [--article ART006]
  natural --text "第二周五篇文章准备发"
`);
}
