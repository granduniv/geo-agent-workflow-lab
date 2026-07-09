export function buildConfirmationSheet(task, selectedMedia, totalPrice, context = {}) {
  return {
    taskId: task.taskId,
    mode: context.mode || "API 主路径",
    status: context.status || "need_review",
    title: task.title,
    contentSummary: summarize(task.content),
    companyName: task.companyName,
    filters: task.filters,
    budget: task.budget,
    accountBalance: context.accountBalance ?? null,
    candidateCount: context.candidateCount ?? selectedMedia.length,
    selectedMedia: selectedMedia.map((media) => ({
      id: media.id,
      name: media.name,
      price: media.price,
      area: media.area,
      industry: media.industry,
      reason: media.reason
    })),
    totalPrice,
    autoId: context.autoId || "",
    images: (task.images || []).map((image) => ({
      localFile: image.localFile,
      insertAfter: image.insertAfter || "",
      suggestedName: image.suggestedName,
      confirmedName: image.confirmedName || "",
      uploaded: Boolean(image.uploaded),
      named: Boolean(image.confirmedName)
    })),
    requirements: task.requirements ?? 0,
    nextAction: context.nextAction || "停在 payRelease 前，等待人工批准。",
    willCharge: false,
    feishuTarget: task.feishuTarget || ""
  };
}

function summarize(content = "") {
  const text = String(content).replace(/\s+/g, " ").trim();
  return text.length > 120 ? `${text.slice(0, 120)}...` : text;
}
