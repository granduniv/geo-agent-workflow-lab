const cdpBase = "http://localhost:3456";

export async function openTab(url) {
  const response = await fetch(`${cdpBase}/new?url=${encodeURIComponent(url)}`);
  if (!response.ok) throw new Error(`打开浏览器失败：${response.status}`);
  return response.json();
}

export async function evalTab(targetId, code) {
  const response = await fetch(`${cdpBase}/eval?target=${encodeURIComponent(targetId)}`, {
    method: "POST",
    body: code
  });
  if (!response.ok) throw new Error(`浏览器 eval 失败：${response.status}`);
  const result = await response.json();
  if (result.error) throw new Error(result.error);
  if (typeof result.value === "string") return JSON.parse(result.value);
  if (result.value && typeof result.value === "object") return result.value;
  throw new Error(`无法解析浏览器返回值：${String(result.value)}`);
}

export async function closeTab(targetId) {
  if (!targetId) return;
  await fetch(`${cdpBase}/close?target=${encodeURIComponent(targetId)}`).catch(() => {});
}
