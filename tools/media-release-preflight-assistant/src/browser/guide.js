export function buildBrowserReviewGuide(taskLog) {
  const autoId = taskLog.autoId || "";
  return {
    mode: "Chrome 兜底",
    entryUrls: [
      autoId ? `https://www.mjqishi.com/user/release/create?autoId=${autoId}` : "https://www.mjqishi.com/user/release/selectMedia",
      autoId ? `https://www.mjqishi.com/user/release/payRelease?autoId=${autoId}` : "https://www.mjqishi.com/user/release/list"
    ],
    checklist: [
      "确认已登录媒介骑士。",
      "核对标题、正文、媒体数量和总金额。",
      "逐张检查图片是否显示。",
      "逐张检查图片名称是否为“企业名称-备注类型-关键信息”。",
      "确认特殊备注与确认单一致。",
      "停在提交 / 发布 / 支付 / 下单前，等待人工批准。"
    ],
    blockedWhen: [
      "验证码出现。",
      "登录过期。",
      "金额与确认单不一致。",
      "媒体数量与确认单不一致。",
      "图片未显示或名称无法确认。"
    ]
  };
}

export async function openBrowserReview(taskLog, fetchImpl = globalThis.fetch) {
  const autoId = taskLog.autoId || "";
  if (!autoId) {
    return { ok: false, message: "缺少 autoId，无法打开浏览器复核页。" };
  }
  const url = `https://www.mjqishi.com/user/release/payRelease?autoId=${encodeURIComponent(autoId)}`;
  try {
    const response = await fetchImpl(`http://localhost:3456/new?url=${encodeURIComponent(url)}`);
    const data = await response.json();
    return { ok: true, url, targetId: data.targetId || "" };
  } catch (error) {
    return { ok: false, url, message: `Chrome CDP 不可用：${error.message}` };
  }
}
