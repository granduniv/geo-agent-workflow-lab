import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
let localEnvLoaded = false;

export function getRootDir() {
  return rootDir;
}

export function loadJson(relativePath) {
  const fullPath = path.join(rootDir, relativePath);
  return JSON.parse(fs.readFileSync(fullPath, "utf8"));
}

export function getApiConfig() {
  loadLocalEnv();
  return {
    baseUrl: process.env.MJQISHI_API_BASE_URL || "https://www.mjqishi.com",
    method: process.env.MJQISHI_API_METHOD || "POST",
    accessKey: process.env.MJQISHI_ACCESS_KEY,
    secretKey: process.env.MJQISHI_SECRET_KEY
  };
}

function loadLocalEnv() {
  if (localEnvLoaded) return;
  localEnvLoaded = true;
  const envPath = path.join(rootDir, ".env.local");
  if (!fs.existsSync(envPath)) return;

  const lines = fs.readFileSync(envPath, "utf8").split(/\r?\n/);
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;
    const index = trimmed.indexOf("=");
    if (index === -1) continue;
    const key = trimmed.slice(0, index).trim();
    const value = trimmed.slice(index + 1).trim().replace(/^["']|["']$/g, "");
    if (!process.env[key]) process.env[key] = value;
  }
}

export function assertSecrets(config = getApiConfig()) {
  const missing = [];
  if (!config.accessKey) missing.push("MJQISHI_ACCESS_KEY");
  if (!config.secretKey) missing.push("MJQISHI_SECRET_KEY");
  if (missing.length > 0) {
    throw new Error(`缺少环境变量：${missing.join("、")}`);
  }
}

export function nowIso() {
  return new Date().toISOString();
}

export function writeJson(relativePath, data) {
  const fullPath = path.join(rootDir, relativePath);
  fs.mkdirSync(path.dirname(fullPath), { recursive: true });
  fs.writeFileSync(fullPath, `${JSON.stringify(data, null, 2)}\n`, "utf8");
  return fullPath;
}

export function readTask(taskPath) {
  const fullPath = path.isAbsolute(taskPath) ? taskPath : path.join(rootDir, taskPath);
  return JSON.parse(fs.readFileSync(fullPath, "utf8"));
}
