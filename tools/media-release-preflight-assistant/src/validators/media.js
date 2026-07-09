export function validateBudget(totalPrice, budget) {
  if (!budget) return { ok: true, totalPrice, budget, message: "未设置预算。" };
  if (totalPrice <= budget) {
    return { ok: true, totalPrice, budget, message: "媒体总价未超过预算。" };
  }
  return { ok: false, totalPrice, budget, message: "媒体总价超过预算。" };
}

export function validateSelectedMedia(selectedMedia, expectedCount) {
  const failures = [];
  const seen = new Set();

  if (!selectedMedia.length) failures.push("未选择媒体。");
  if (expectedCount && selectedMedia.length !== expectedCount) {
    failures.push(`已选媒体数量为 ${selectedMedia.length}，不等于目标数量 ${expectedCount}。`);
  }

  for (const media of selectedMedia) {
    if (!media.id) failures.push("存在缺少媒体 ID 的媒体。");
    if (!media.name) failures.push("存在缺少媒体名称的媒体。");
    if (media.price === undefined || media.price === null) failures.push(`媒体 ${media.name || media.id} 缺少价格。`);
    if (seen.has(media.id)) failures.push(`媒体重复：${media.id}。`);
    seen.add(media.id);
  }

  return { ok: failures.length === 0, failures };
}
