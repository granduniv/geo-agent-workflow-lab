import { compareMedia } from "./compare.js";
import { defaultPlanPath, parseWeeklyPlan } from "./planParser.js";
import { writeJson } from "../config.js";

export async function comparePlan({ planPath = "", articleId = "", limitPerArticle = 3 } = {}) {
  const articles = parseWeeklyPlan(planPath || defaultPlanPath)
    .filter((article) => !articleId || article.articleId === articleId);
  const results = [];
  for (const article of articles) {
    const platforms = [...article.priorityPlatforms, ...article.backupPlatforms].slice(0, limitPerArticle);
    const platformResults = [];
    for (const platform of platforms) {
      const compared = await compareMedia({ keyword: platform, mediaType: "web" });
      platformResults.push({
        platformKeyword: platform,
        reportPath: compared.reportPath,
        best: compared.report.best,
        recommendation: compared.report.recommendation,
        candidateCount: compared.report.candidates.length,
        platformErrors: compared.report.platformErrors
      });
    }
    results.push({ ...article, comparedPlatforms: platformResults });
  }
  const summary = {
    planPath: planPath || defaultPlanPath,
    articleId: articleId || "ALL",
    generatedAt: new Date().toISOString(),
    results
  };
  const summaryPath = writeJson(`data/reports/plan-compare-${articleId || "all"}-${Date.now()}.json`, summary);
  return { summary, summaryPath };
}

