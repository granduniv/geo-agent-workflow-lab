import { openTab, evalTab } from "../core/cdp.js";

export async function openMjqishiSelection({ keyword }) {
  const target = (await openTab("https://www.mjqishi.com/user/release/selectMedia")).targetId;
  const result = await evalTab(target, `
    (async () => {
      const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
      const input = document.querySelector("input.search_media");
      if (input) {
        input.value = ${JSON.stringify(keyword)};
        input.dispatchEvent(new Event("input", { bubbles: true }));
        document.querySelector(".search_box span")?.click();
        await wait(1500);
      }
      return JSON.stringify({
        ok: true,
        url: location.href,
        title: document.title,
        stopBeforeCreateOrder: true,
        text: document.body.innerText.slice(0, 1200)
      });
    })()
  `);
  return { targetId: target, ...result };
}

