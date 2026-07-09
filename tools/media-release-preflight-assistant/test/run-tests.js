import assert from "node:assert/strict";
import { maskObject, removeSecretsFromText } from "../src/core/mask.js";
import { selectMediaWithinBudget } from "../src/workflow/mediaSelector.js";
import { releaseOrder } from "../src/workflow/publisher.js";
import { verifyPreRelease, buildVisibilitySchedule } from "../src/validators/completion.js";
import { SafetyError } from "../src/core/errors.js";
import { MjqishiClient } from "../src/api/client.js";
import { buildReleaseRows, publishedUrlRows } from "../src/workflow/releaseRows.js";

async function testMasking() {
  const masked = maskObject({ accessKey: "1234567890", nested: { secretKey: "abcdefghi" } });
  assert.equal(masked.accessKey, "12***90");
  assert.equal(masked.nested.secretKey, "ab***hi");
  assert.equal(removeSecretsFromText("key is 1234567890", ["1234567890"]), "key is 12***90");
}

async function testMediaSelection() {
  const { selected, total } = selectMediaWithinBudget([
    { mediaId: "a", mediaName: "A", price: 500 },
    { mediaId: "b", mediaName: "B", price: 200 },
    { mediaId: "c", mediaName: "C", price: 900 }
  ], 800, 2);
  assert.deepEqual(selected.map((item) => item.id), ["b", "a"]);
  assert.equal(total, 700);
}

async function testReleaseGuard() {
  await assert.rejects(
    () => releaseOrder({ autoId: "123", approval: "NO" }, { client: {} }),
    SafetyError
  );
}

async function testPreReleaseVerify() {
  const report = await verifyPreRelease({
    taskId: "t1",
    title: "标题",
    content: "正文",
    budget: 1000,
    mediaCount: 1,
    totalPrice: 200,
    selectedMedia: [{ id: "m1", name: "媒体", price: 200 }],
    images: [{ localFile: "/tmp/a.jpg", suggestedName: "Example Co-实际案例-客厅" }]
  });
  assert.equal(report.result, "fail");
  assert.equal(report.failures.includes("尚未生成 autoId，不能作为发布前验收。"), true);
}

async function testVisibilitySchedule() {
  const schedule = buildVisibilitySchedule({ taskId: "t1", autoId: "a1", title: "标题", companyName: "品牌" });
  assert.equal(schedule.length, 5);
  assert.equal(schedule[0].uniqueKey, "a1-visibility-1d");
}

async function testConfirmMediaUsesJson() {
  let captured = null;
  const fakeFetch = async (url, init) => {
    captured = { url: String(url), init };
    return {
      ok: true,
      status: 200,
      text: async () => JSON.stringify({ code: 0, autoId: "a1" })
    };
  };
  const client = new MjqishiClient({ baseUrl: "https://example.com", method: "POST", accessKey: "ak12345", secretKey: "sk12345" }, fakeFetch);
  await client.confirmMedia([{ media: 1, priceIndex: 1 }]);
  assert.equal(captured.init.headers["content-type"], "application/json;charset=UTF-8");
  assert.equal(JSON.parse(captured.init.body).selectMedias[0].media, 1);
}

async function testReleaseRowsExtractLinks() {
  const payload = {
    releases: [{ id: 1, autoId: "auto-1", stateStr: "发布完成", title: "标题" }],
    releaseMediaObj: {
      1: {
        rmArr: [
          {
            id: 10,
            mediaName: "示例媒体",
            mState: "已经出稿",
            link: "https://Example.com/a?utm=1#top",
            linkAt: "2026-06-29 00:00:00"
          },
          {
            id: 11,
            mediaName: "拒稿媒体",
            mState: "媒体拒稿",
            link: ""
          }
        ]
      }
    }
  };
  const rows = buildReleaseRows(payload);
  assert.equal(rows.length, 2);
  assert.equal(rows[0].uniqueKey, "auto-1-10");
  assert.equal(rows[0].domain, "example.com");
  assert.equal(rows[0].normalizedLink, "https://example.com/a");
  assert.equal(publishedUrlRows(payload).length, 1);
}

await testMasking();
await testMediaSelection();
await testReleaseGuard();
await testPreReleaseVerify();
await testVisibilitySchedule();
await testConfirmMediaUsesJson();
await testReleaseRowsExtractLinks();

console.log("全部测试通过。");
