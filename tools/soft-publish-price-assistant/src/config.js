import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const workspaceDir = path.resolve(rootDir, "..");

export function readMjqishiEnv() {
  const envPath = path.join(rootDir, ".env.local");
  if (fs.existsSync(envPath)) {
    for (const line of fs.readFileSync(envPath, "utf8").split(/\r?\n/)) {
      const index = line.indexOf("=");
      if (index > 0 && !process.env[line.slice(0, index)]) {
        process.env[line.slice(0, index)] = line.slice(index + 1).trim();
      }
    }
  }
  return {
    baseUrl: process.env.MJQISHI_API_BASE_URL || "https://www.mjqishi.com",
    accessKey: process.env.MJQISHI_ACCESS_KEY,
    secretKey: process.env.MJQISHI_SECRET_KEY
  };
}

export function writeJson(relativePath, data) {
  const fullPath = path.join(rootDir, relativePath);
  fs.mkdirSync(path.dirname(fullPath), { recursive: true });
  fs.writeFileSync(fullPath, `${JSON.stringify(data, null, 2)}\n`, "utf8");
  return fullPath;
}

export function readJson(filePath) {
  const fullPath = path.isAbsolute(filePath) ? filePath : path.join(rootDir, filePath);
  return JSON.parse(fs.readFileSync(fullPath, "utf8"));
}
