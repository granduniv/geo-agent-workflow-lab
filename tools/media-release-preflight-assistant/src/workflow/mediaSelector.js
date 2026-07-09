function getMediaId(media) {
  return media.mediaId ?? media.id ?? media.mId ?? media.media;
}

function getMediaName(media) {
  return media.mediaName ?? media.name ?? media.title ?? "";
}

export function getMediaPrice(media) {
  const raw = media.price ?? media.mediaPrice ?? media.money ?? media.userPrice ?? 0;
  if (typeof raw === "number") return raw;
  const match = String(raw).match(/\d+(?:\.\d+)?/);
  return match ? Number(match[0]) : 0;
}

export function normalizeMedia(media) {
  return {
    id: getMediaId(media),
    name: getMediaName(media),
    price: getMediaPrice(media),
    area: media.area ?? media.areaName ?? "",
    industry: media.industryType ?? media.industry ?? "",
    raw: media
  };
}

export function selectMediaWithinBudget(candidates, budget, targetCount) {
  const normalized = candidates.map(normalizeMedia).filter((item) => item.id && item.price >= 0);
  const sorted = normalized.sort((a, b) => a.price - b.price);
  const selected = [];
  const seen = new Set();
  let total = 0;

  for (const media of sorted) {
    if (targetCount && selected.length >= targetCount) break;
    if (seen.has(media.id)) continue;
    if (budget && total + media.price > budget) continue;
    selected.push({
      ...media,
      reason: "价格在预算内，且按低价优先进入候选。"
    });
    seen.add(media.id);
    total += media.price;
  }

  return { selected, total };
}

export function toConfirmMediaPayload(selected) {
  return selected.map((media) => ({
    media: media.id,
    priceIndex: 1
  }));
}
