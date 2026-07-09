import { loadJson, nowIso } from "../config.js";
import { MjqishiClient } from "../api/client.js";
import { SafetyError, WorkflowError } from "../core/errors.js";
import { buildConfirmationSheet } from "./confirmation.js";
import { ensureTaskId, saveTaskLog } from "./taskStore.js";
import { selectMediaWithinBudget, toConfirmMediaPayload } from "./mediaSelector.js";
import { validateBudget } from "../validators/media.js";

function extractMediaArray(apiData) {
  const data = apiData?.data ?? apiData;
  if (Array.isArray(data?.mediaArr)) return data.mediaArr;
  if (Array.isArray(data?.data?.mediaArr)) return data.data.mediaArr;
  if (Array.isArray(data?.result?.mediaArr)) return data.result.mediaArr;
  return [];
}

function buildMediaListParams(task, page = 1) {
  const filters = task.filters || {};
  const params = {
    page,
    mediaType: filters.mediaType ?? 2,
    price: filters.priceRange ?? "",
    follower: filters.follower ?? "",
    sort: filters.sort ?? 5,
    keyWord: filters.keyword ?? task.keyword ?? ""
  };
  if (Array.isArray(filters.params) && filters.params.length > 0) params.params = filters.params;
  if (typeof filters.params === "string" && filters.params) params.params = filters.params;
  return params;
}

export async function prepareTask(task, options = {}) {
  ensureTaskId(task);
  const rules = loadJson("configs/media-rules.json");
  let candidates = task.candidateMedia || [];
  let accountBalance = null;
  const apiResponses = [];

  if (options.live) {
    const client = options.client || new MjqishiClient();
    const moneyResponse = await client.money();
    apiResponses.push(moneyResponse);
    accountBalance = moneyResponse.data?.user?.money ?? moneyResponse.data?.data?.user?.money ?? null;

    candidates = [];
    for (let page = 1; page <= rules.maxPagesPerRun; page += 1) {
      const response = await client.mediaList(buildMediaListParams(task, page));
      apiResponses.push(response);
      candidates.push(...extractMediaArray(response));
      if (candidates.length >= rules.maxCandidates) break;
    }
  }

  const targetCount = task.mediaCount || task.targetMediaCount || 1;
  const { selected, total } = selectMediaWithinBudget(candidates, task.budget, targetCount);
  const budgetResult = validateBudget(total, task.budget);
  if (!budgetResult.ok) {
    throw new WorkflowError("媒体总价超过预算。", budgetResult);
  }

  const confirmation = buildConfirmationSheet(task, selected, total, {
    accountBalance,
    candidateCount: candidates.length,
    mode: options.live ? "API 主路径" : "干跑模式",
    status: "need_review"
  });

  const logPath = saveTaskLog({
    ...task,
    status: "need_review",
    selectedMedia: selected,
    totalPrice: total,
    confirmation,
    apiResponses,
    updatedAt: nowIso()
  });

  return { confirmation, logPath };
}

export async function createOrder(task, options = {}) {
  if (!options.allowCreateOrder) {
    throw new SafetyError("创建待确认订单需要传入 --allow-create-order。");
  }
  ensureTaskId(task);
  if (!task.selectedMedia?.length && !task.candidateMedia?.length) {
    throw new WorkflowError("创建订单必须使用已生成确认单的任务日志，或提供候选媒体。");
  }

  const prepared = task.selectedMedia?.length
    ? { selected: task.selectedMedia, total: task.totalPrice }
    : selectMediaWithinBudget(task.candidateMedia || [], task.budget, task.mediaCount || 1);

  if (!prepared.selected.length) {
    throw new WorkflowError("没有可用媒体，不能生成订单。");
  }
  const client = options.client || new MjqishiClient();
  const apiResponses = [];
  let autoId = task.autoId || "";
  let confirmResponse = null;
  if (!autoId) {
    confirmResponse = await client.confirmMedia(toConfirmMediaPayload(prepared.selected));
    apiResponses.push(confirmResponse);
    autoId = extractAutoId(confirmResponse);
  }
  if (!autoId) throw new WorkflowError("confirmMedia 未返回 autoId。", confirmResponse);

  const createResponse = await client.create(autoId, task.title, task.content);
  apiResponses.push(createResponse);
  const createdAutoId = extractAutoId(createResponse) || autoId;
  if (String(createdAutoId) !== String(autoId)) {
    throw new WorkflowError("create 返回的 autoId 与 confirmMedia 不一致。", { autoId, createdAutoId });
  }
  const allInfoResponse = await client.allInfo(autoId);
  apiResponses.push(allInfoResponse);
  const orderCheck = verifyOrderAgainstSelection(allInfoResponse.data, prepared.selected);
  if (!orderCheck.ok) {
    throw new WorkflowError("订单反查校验失败。", orderCheck);
  }

  const taskLog = {
    ...task,
    status: "content_created",
    autoId,
    selectedMedia: prepared.selected,
    totalPrice: orderCheck.totalPrice || prepared.total,
    orderCheck,
    apiResponses,
    updatedAt: nowIso()
  };
  const logPath = saveTaskLog(taskLog);
  return { autoId, logPath, confirmResponse, createResponse };
}

function verifyOrderAgainstSelection(allInfo, selected) {
  const mediaArr = Array.isArray(allInfo?.mediaArr) ? allInfo.mediaArr : [];
  const failures = [];
  const selectedIds = new Set(selected.map((item) => Number(item.id)));
  if (!mediaArr.length) failures.push("allInfo 未返回媒体列表。");
  for (const media of mediaArr) {
    if (!selectedIds.has(Number(media.id))) failures.push(`反查媒体不在已选列表中：${media.id}。`);
  }
  for (const media of selected) {
    const found = mediaArr.find((item) => Number(item.id) === Number(media.id));
    if (!found) failures.push(`已选媒体未在订单中出现：${media.id}。`);
    if (found && Number(found.mediaPrice) !== Number(media.price)) {
      failures.push(`媒体价格不一致：${media.id}，确认单 ${media.price}，订单 ${found.mediaPrice}。`);
    }
  }
  return {
    ok: failures.length === 0,
    failures,
    orderState: allInfo?.release?.stateStr || "",
    totalPrice: mediaArr.reduce((sum, item) => sum + Number(item.mediaPrice || 0), 0),
    mediaCount: mediaArr.length
  };
}

export async function releaseOrder({ autoId, requirements = 0, releaseTime = "", approval }, options = {}) {
  if (approval !== "PAY_RELEASE_APPROVED") {
    throw new SafetyError("最终发布被阻止：必须传入 --approval PAY_RELEASE_APPROVED。");
  }
  if (!autoId) throw new SafetyError("最终发布被阻止：缺少 autoId。");
  const client = options.client || new MjqishiClient();
  return client.payRelease(autoId, requirements, releaseTime);
}

function extractAutoId(response) {
  const data = response?.data ?? {};
  return data.autoId ?? data.data?.autoId ?? data.result?.autoId ?? data.release?.autoId ?? "";
}
