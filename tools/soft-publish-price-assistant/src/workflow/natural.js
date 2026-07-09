import { comparePlan } from "./planCompare.js";
import { defaultPlanPath, extractArticleIds, parseWeeklyPlan } from "./planParser.js";

export async function naturalRun({ text }) {
  const articleIds = extractArticleIds(text);
  const wantsSecondWeek = /第二周|五篇|5\s*篇/.test(text);
  const wantsCompare = /比价|价格|便宜|发/.test(text);
  if (wantsSecondWeek && wantsCompare) {
    if (articleIds.length === 1) {
      return comparePlan({ planPath: defaultPlanPath, articleId: articleIds[0] });
    }
    return comparePlan({ planPath: defaultPlanPath });
  }
  return {
    ok: false,
    message: "无法从自然语言中确定任务。当前支持：第二周五篇文章准备发 / ART006 准备发。",
    parsedArticles: parseWeeklyPlan(defaultPlanPath).map((item) => ({
      articleId: item.articleId,
      title: item.title,
      priorityPlatforms: item.priorityPlatforms,
      backupPlatforms: item.backupPlatforms
    }))
  };
}

