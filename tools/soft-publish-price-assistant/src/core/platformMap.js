const platformRules = [
  { pattern: /Example Brand/, purchasable: false, reason: "自有账号，不进入付费平台比价。" },
  { pattern: /抖音|短视频/, qichachaNavId: 13, mjqishiMediaType: 2125, mediaType: "short-video" },
  { pattern: /微信|公众号/, qichachaNavId: 3, mjqishiMediaType: 2219, mediaType: "wechat" },
  { pattern: /微博/, qichachaNavId: 4, mjqishiMediaType: 2220, mediaType: "weibo" },
  { pattern: /小红书/, qichachaNavId: 10, mjqishiMediaType: 1009, mediaType: "xhs" },
  { pattern: /头条号|搜狐号|网易号|住小帮|什么值得买/, qichachaNavId: 40, mjqishiMediaType: 1009, mediaType: "self-media" },
  { pattern: /海外/, qichachaNavId: 47, mjqishiMediaType: 2392, mediaType: "overseas" }
];

export function resolvePlatformKeyword(keyword, fallbackMediaType = "web") {
  const text = String(keyword || "");
  for (const rule of platformRules) {
    if (rule.pattern.test(text)) {
      return {
        keyword: normalizeSearchKeyword(text),
        purchasable: rule.purchasable !== false,
        reason: rule.reason || "",
        qichachaNavId: rule.qichachaNavId || 46,
        mjqishiMediaType: rule.mjqishiMediaType || 2,
        mediaType: rule.mediaType || fallbackMediaType
      };
    }
  }
  return {
    keyword: normalizeSearchKeyword(text),
    purchasable: true,
    reason: "",
    qichachaNavId: 46,
    mjqishiMediaType: 2,
    mediaType: fallbackMediaType
  };
}

function normalizeSearchKeyword(keyword) {
  return keyword
    .replace(/^第三方/, "")
    .replace(/账号$/, "")
    .replace(/门店页$/, "")
    .replace(/店铺页$/, "")
    .trim();
}

