#!/usr/bin/env node
import { getApiConfig, assertSecrets, readTask } from "./config.js";
import fs from "node:fs";
import path from "node:path";
import readline from "node:readline/promises";
import { MjqishiClient } from "./api/client.js";
import { parseTaskText } from "./workflow/parser.js";
import { prepareTask, createOrder, releaseOrder } from "./workflow/publisher.js";
import { saveReport } from "./workflow/taskStore.js";
import { verifyPreRelease, verifyPostRelease } from "./validators/completion.js";
import { buildBrowserReviewGuide } from "./browser/guide.js";
import { openBrowserReview } from "./browser/guide.js";
import { buildFeishuRows } from "./feishu/export.js";
import { SafetyError, WorkflowError } from "./core/errors.js";

const args = process.argv.slice(2);
const command = args[0] || "help";

main().catch((error) => {
  if (error instanceof SafetyError || error instanceof WorkflowError) {
    console.error(JSON.stringify({ ok: false, type: error.name, message: error.message, details: error.details || {} }, null, 2));
    process.exit(2);
  }
  console.error(JSON.stringify({ ok: false, message: error.message }, null, 2));
  process.exit(1);
});

async function main() {
  if (command === "help") return printHelp();
  if (command === "setup") return setupCommand();
  if (command === "smoke") return smokeCommand();
  if (command === "doctor") return doctor();
  if (command === "parse") return parseCommand();
  if (command === "class") return callApi("mediaClass");
  if (command === "money") return callApi("money");
  if (command === "prepare") return prepareCommand();
  if (command === "create-order") return createOrderCommand();
  if (command === "release") return releaseCommand();
  if (command === "verify") return verifyCommand();
  if (command === "browser-guide") return browserGuideCommand();
  if (command === "open-review") return openReviewCommand();
  if (command === "feishu-rows") return feishuRowsCommand();
  throw new Error(`未知命令：${command}`);
}

function option(name, fallback = "") {
  const index = args.indexOf(name);
  if (index === -1) return fallback;
  return args[index + 1] ?? fallback;
}

function flag(name) {
  return args.includes(name);
}

function print(data) {
  console.log(JSON.stringify(data, null, 2));
}

function printHelp() {
  console.log(`媒介骑士浏览器助手

命令：
  doctor
  setup
  smoke
  parse --text "自然语言任务"
  class
  money
  prepare --task samples/task.sample.json [--dry-run|--live]
  create-order --task samples/task.sample.json --allow-create-order
  verify --task-log data/tasks/xxx.json --stage pre-release|post-release
  browser-guide --task-log data/tasks/xxx.json
  open-review --task-log data/tasks/xxx.json
  feishu-rows --task-log data/tasks/xxx.json
  release --auto-id AUTO_ID --requirements 0 --approval PAY_RELEASE_APPROVED
`);
}

async function setupCommand() {
  if (args.includes("--access-key") || args.includes("--secret-key")) {
    throw new Error("为避免密钥进入 shell 历史，setup 不接受命令行密钥参数。请直接运行 node src/index.js setup。");
  }
  let accessKey = process.env.MJQISHI_ACCESS_KEY || "";
  let secretKey = process.env.MJQISHI_SECRET_KEY || "";
  if ((!accessKey || !secretKey) && process.stdin.isTTY) {
    const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
    accessKey = accessKey || (await rl.question("Access Key: "));
    secretKey = secretKey || (await rl.question("Secret Key: "));
    rl.close();
  }
  if (!accessKey || !secretKey) {
    throw new Error("缺少密钥。请运行 node src/index.js setup 后按提示输入，或手动编辑 .env.local。");
  }
  const envPath = path.resolve(" .env.local".trim());
  const content = [
    `MJQISHI_ACCESS_KEY=${accessKey}`,
    `MJQISHI_SECRET_KEY=${secretKey}`,
    "MJQISHI_API_BASE_URL=https://www.mjqishi.com",
    "MJQISHI_API_METHOD=POST",
    ""
  ].join("\n");
  fs.writeFileSync(envPath, content, { mode: 0o600 });
  print({ ok: true, file: envPath, secretVisible: false });
}

function doctor() {
  const config = getApiConfig();
  const missing = [];
  if (!config.accessKey) missing.push("MJQISHI_ACCESS_KEY");
  if (!config.secretKey) missing.push("MJQISHI_SECRET_KEY");
  print({
    ok: missing.length === 0,
    node: process.version,
    apiBaseUrl: config.baseUrl,
    apiMethod: config.method,
    missing,
    secretVisible: false
  });
}

function parseCommand() {
  const text = option("--text");
  if (!text) throw new Error("缺少 --text。");
  print(parseTaskText(text));
}

async function callApi(name) {
  assertSecrets();
  const client = new MjqishiClient();
  const result = await client[name]();
  print(result);
}

async function smokeCommand() {
  assertSecrets();
  const client = new MjqishiClient();
  const checks = [];
  for (const name of ["money", "mediaClass"]) {
    try {
      const result = await client[name]();
      checks.push({
        name,
        ok: result.ok,
        status: result.status,
        code: result.data?.code ?? result.data?.data?.code ?? "",
        hasData: Boolean(result.data && Object.keys(result.data).length)
      });
    } catch (error) {
      checks.push({ name, ok: false, error: error.message });
    }
  }
  try {
    const result = await client.mediaList({ page: 1, mediaType: 2, price: "0-100", follower: "", sort: 5, keyWord: "家装" });
    const data = result.data?.data ?? result.data ?? {};
    checks.push({
      name: "mediaList",
      ok: result.ok,
      status: result.status,
      code: result.data?.code ?? result.data?.data?.code ?? "",
      hasMediaArr: Array.isArray(data.mediaArr) || Array.isArray(data?.result?.mediaArr),
      totalCount: data.totalCount ?? data.totolCount ?? data?.result?.totalCount ?? data?.result?.totolCount ?? ""
    });
  } catch (error) {
    checks.push({ name: "mediaList", ok: false, error: error.message });
  }
  print({ ok: checks.every((item) => item.ok), mode: "只读 API 验证", checks });
}

async function prepareCommand() {
  const taskPath = option("--task");
  if (!taskPath) throw new Error("缺少 --task。");
  const task = readTask(taskPath);
  const result = await prepareTask(task, { live: flag("--live") && !flag("--dry-run") });
  print(result);
}

async function createOrderCommand() {
  const taskPath = option("--task");
  if (!taskPath) throw new Error("缺少 --task。");
  const task = readTask(taskPath);
  const result = await createOrder(task, { allowCreateOrder: flag("--allow-create-order") });
  print(result);
}

async function releaseCommand() {
  const result = await releaseOrder({
    autoId: option("--auto-id"),
    requirements: Number(option("--requirements", "0")),
    releaseTime: option("--release-time", ""),
    approval: option("--approval")
  });
  print(result);
}

async function verifyCommand() {
  const taskLogPath = option("--task-log");
  if (!taskLogPath) throw new Error("缺少 --task-log。");
  const taskLog = readTask(taskLogPath);
  const stage = option("--stage", "pre-release");
  const report = stage === "post-release" ? await verifyPostRelease(taskLog) : await verifyPreRelease(taskLog);
  const reportPath = saveReport(report);
  print({ report, reportPath });
}

function browserGuideCommand() {
  const taskLogPath = option("--task-log");
  if (!taskLogPath) throw new Error("缺少 --task-log。");
  print(buildBrowserReviewGuide(readTask(taskLogPath)));
}

async function openReviewCommand() {
  const taskLogPath = option("--task-log");
  if (!taskLogPath) throw new Error("缺少 --task-log。");
  print(await openBrowserReview(readTask(taskLogPath)));
}

function feishuRowsCommand() {
  const taskLogPath = option("--task-log");
  if (!taskLogPath) throw new Error("缺少 --task-log。");
  print(buildFeishuRows(readTask(taskLogPath)));
}
