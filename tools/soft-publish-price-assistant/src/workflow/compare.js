import { searchMjqishiMedia } from "../platforms/mjqishi.js";
import { searchQichachaMedia } from "../platforms/qichacha.js";
import { chooseBestPrice, normalizeName, sortByPrice } from "../core/normalize.js";
import { writeJson } from "../config.js";
import { resolvePlatformKeyword } from "../core/platformMap.js";

export async function compareMedia({ keyword, mediaType = "web" }) {
  const resolved = resolvePlatformKeyword(keyword, mediaType);
  if (!resolved.purchasable) {
    const report = {
      keyword,
      mediaType: resolved.mediaType,
      generatedAt: new Date().toISOString(),
      platformErrors: {},
      candidates: [],
      best: null,
      recommendation: resolved.reason
    };
    const reportPath = writeJson(`data/reports/compare-${keyword}-${Date.now()}.json`, report);
    return { report, reportPath };
  }
  const [mjqishi, qichacha] = await Promise.all([
    searchMjqishiMedia({ keyword: resolved.keyword, mediaType: resolved.mjqishiMediaType }).catch((error) => ({ error: error.message, items: [] })),
    searchQichachaMedia({ keyword: resolved.keyword, navId: resolved.qichachaNavId }).catch((error) => ({ error: error.message, items: [] }))
  ]);
  const mjqishiItems = Array.isArray(mjqishi) ? mjqishi : [];
  const qichachaItems = Array.isArray(qichacha) ? qichacha : [];
  const all = [...mjqishiItems, ...qichachaItems].map((item) => ({
    ...item,
    normalizedName: normalizeName(item.mediaName)
  }));
  const exactish = all.filter((item) => item.normalizedName.includes(normalizeName(keyword)) || normalizeName(keyword).includes(item.normalizedName));
  const candidates = exactish.length ? exactish : all;
  const best = chooseBestPrice(candidates);
  const report = {
    keyword,
    resolvedKeyword: resolved.keyword,
    mediaType: resolved.mediaType,
    platformRoute: {
      qichachaNavId: resolved.qichachaNavId,
      mjqishiMediaType: resolved.mjqishiMediaType
    },
    generatedAt: new Date().toISOString(),
    platformErrors: {
      mjqishi: Array.isArray(mjqishi) ? "" : mjqishi.error,
      qichacha: Array.isArray(qichacha) ? "" : qichacha.error
    },
    candidates: sortByPrice(candidates).map(stripRaw),
    best: best ? stripRaw(best) : null,
    recommendation: best ? `选择 ${best.platform}，价格 ${best.price} 元，媒体 ${best.mediaName}。` : "未找到可比价媒体。"
  };
  const reportPath = writeJson(`data/reports/compare-${keyword}-${Date.now()}.json`, report);
  return { report, reportPath };
}

function stripRaw(item) {
  const { raw, ...rest } = item;
  return rest;
}
