import assert from "node:assert/strict";
import { normalizeName, chooseBestPrice } from "../src/core/normalize.js";
import { extractArticleIds, parseWeeklyPlan } from "../src/workflow/planParser.js";
import { resolvePlatformKeyword } from "../src/core/platformMap.js";

assert.equal(normalizeName("博客园（GEO排名可发）"), "博客园");
assert.equal(normalizeName("博客园（GEO可发，可带联系方式）"), "博客园");

const best = chooseBestPrice([
  { platform: "mjqishi", price: 8 },
  { platform: "qichacha", price: 3 }
]);
assert.equal(best.platform, "qichacha");

assert.deepEqual(extractArticleIds("ART006 和 ART009 准备发"), ["ART006", "ART009"]);

const plan = parseWeeklyPlan();
assert.equal(plan.length, 5);
assert.equal(plan[0].articleId, "ART006");
assert.equal(plan[0].priorityPlatforms.includes("搜狐号"), true);

assert.equal(resolvePlatformKeyword("Example Brand抖音号").purchasable, false);
assert.equal(resolvePlatformKeyword("抖音").qichachaNavId, 13);
assert.equal(resolvePlatformKeyword("搜狐号").mjqishiMediaType, 1009);

console.log("全部测试通过。");
