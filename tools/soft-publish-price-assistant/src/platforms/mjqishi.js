import { readMjqishiEnv } from "../config.js";

function encodeForm(payload) {
  const form = new URLSearchParams();
  for (const [key, value] of Object.entries(payload)) {
    if (value === undefined || value === null || value === "") continue;
    form.set(key, typeof value === "object" ? JSON.stringify(value) : String(value));
  }
  return form;
}

export async function searchMjqishiMedia({ keyword, mediaType = 2 }) {
  const config = readMjqishiEnv();
  if (!config.accessKey || !config.secretKey) {
    throw new Error("缺少媒介骑士密钥，无法比价。");
  }
  const response = await fetch(`${config.baseUrl.replace(/\/$/, "")}/api/mjqs/userkey/mediaList`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded;charset=UTF-8" },
    body: encodeForm({
      accessKey: config.accessKey,
      secretKey: config.secretKey,
      page: 1,
      mediaType,
      keyWord: keyword,
      sort: 5
    })
  });
  const data = await response.json();
  if (data.code !== 0) throw new Error(`媒介骑士查询失败：${data.msg || data.code}`);
  return (data.mediaArr || []).map((item) => ({
    platform: "mjqishi",
    mediaId: item.id ?? item.mediaId,
    mediaName: item.mediaName,
    normalizedName: "",
    mediaType: item.mediaTypeStr || "网站媒体",
    price: Number(item.price),
    area: item.areaStr || item.area || "",
    industry: item.industryTypeStr || "",
    publishTime: item.hour || "",
    remark: item.note || item.remark || "",
    caseUrl: item.case || item.caseUrl || "",
    raw: item
  }));
}

