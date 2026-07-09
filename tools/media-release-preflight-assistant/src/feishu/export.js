import { buildReleaseRows } from "../workflow/releaseRows.js";

export function buildFeishuRows(taskLog) {
  if (taskLog.releaseListResponse) {
    return buildReleaseRows(taskLog.releaseListResponse);
  }
  if (Array.isArray(taskLog.releaseRows) && taskLog.releaseRows.length) {
    return taskLog.releaseRows;
  }

  const rows = [];
  for (const media of taskLog.selectedMedia || []) {
    rows.push({
      uniqueKey: `${taskLog.autoId || taskLog.taskId}-${media.id}`,
      taskId: taskLog.taskId,
      autoId: taskLog.autoId || "",
      mediaId: media.id,
      mediaName: media.name,
      price: media.price,
      status: "待发布",
      link: "",
      baiduIndexed: "",
      aiVisible: "",
      favoriteStatus: ""
    });
  }
  return rows;
}
