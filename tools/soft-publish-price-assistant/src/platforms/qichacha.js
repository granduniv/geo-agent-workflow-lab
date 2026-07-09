import { openTab, evalTab } from "../core/cdp.js";

const mediaUrl = "http://xinwen.7chacha.com/user/media/index";
const publishUrl = "http://xinwen.7chacha.com/user/order/publish.html?nav_id=46";

export async function searchQichachaMedia({ keyword, navId = 46, targetId = "" }) {
  const target = targetId || (await openTab(mediaUrl)).targetId;
  const result = await evalTab(target, `
    (async () => {
      const params = new URLSearchParams({
        nav_id: String(${JSON.stringify(navId)}),
        page: "1",
        limit: "50",
        name: ${JSON.stringify(keyword)},
        price_type: "0"
      });
      const response = await fetch("/user/media/getMediaInfo?" + params.toString(), { credentials: "include" });
      const data = await response.json();
      return JSON.stringify({
        status: data.status,
        msg: data.msg,
        total: data.data && data.data.total,
        list: ((data.data && data.data.data) || []).map((item) => ({
          id: item.id,
          mediaName: item.mediaName,
          price: item.price,
          area: item.diqu || "",
          industry: item.fenLei || "",
          publishTime: item.avg_delivery_speed || "",
          successRate: item.publish_rate || "",
          remark: item.remark || "",
          caseUrl: item.mediaLink || item.linkUrl || ""
        }))
      });
    })()
  `);
  if (result.status !== 1) throw new Error(`7chacha 查询失败：${result.msg || result.status}`);
  return result.list.map((item) => ({
    platform: "qichacha",
    mediaId: item.id,
    mediaName: item.mediaName,
    normalizedName: "",
    mediaType: navIdToLabel(navId),
    price: Number(item.price),
    area: item.area,
    industry: item.industry,
    publishTime: item.publishTime,
    successRate: item.successRate,
    remark: item.remark,
    caseUrl: item.caseUrl,
    raw: item
  }));
}

function navIdToLabel(navId) {
  const map = {
    46: "网媒",
    40: "自媒体",
    47: "海外资源",
    10: "小红书",
    3: "微信",
    4: "微博",
    13: "短视频"
  };
  return map[Number(navId)] || "网媒";
}

export async function prepareQichachaEditor({ media, title, content }) {
  const target = (await openTab(publishUrl)).targetId;
  const result = await evalTab(target, `
    (() => {
      const vm = [...document.querySelectorAll("*")].find((el) => el.__vue__ && el.__vue__.$data && el.__vue__.$data.info !== undefined && el.__vue__.$data.list)?.__vue__;
      if (!vm) return JSON.stringify({ ok: false, reason: "未找到 7chacha 发稿 Vue 实例" });
      window.__softPublishBlockedFinalActions = {
        submitOrder: vm.submitOrder,
        confirmCreateOrder: vm.confirmCreateOrder,
        againCreateOrder: vm.againCreateOrder
      };
      vm.submitOrder = function () { throw new Error("软文发布比价助手已阻止 submitOrder"); };
      vm.confirmCreateOrder = function () { throw new Error("软文发布比价助手已阻止 confirmCreateOrder"); };
      vm.againCreateOrder = function () { throw new Error("软文发布比价助手已阻止 againCreateOrder"); };
      vm.$data.info.biaoti = ${JSON.stringify(title)};
      vm.$data.info.neirong = ${JSON.stringify(content)};
      const editor = window.UE && window.UE.getEditor && window.UE.getEditor("myEditor1");
      if (editor && editor.ready) {
        editor.ready(() => editor.setContent(${JSON.stringify(content)}));
      } else if (editor && editor.setContent) {
        editor.setContent(${JSON.stringify(content)});
      }
      vm.$data.checkItems = [{
        id: Number(${JSON.stringify(media.mediaId)}),
        name: ${JSON.stringify(media.mediaName)},
        price: Number(${JSON.stringify(media.price)}),
        is_tag: ""
      }];
      if (vm.checkedChange) vm.checkedChange();
      vm.nextStep();
      return JSON.stringify({
        ok: true,
        url: location.href,
        title: vm.$data.info.biaoti,
        selectedMedia: vm.$data.checkItems.map((item) => ({ id: item.id, name: item.name, price: item.price })),
        mediaNum: vm.$data.mediaNum,
        mediaPrice: vm.$data.mediaPrice,
        articleOrderStatus: vm.$data.article_order_status,
        stopBeforeSubmit: true,
        finalActionsBlocked: true,
        warning: "已填稿并选媒体，未调用 submitOrder / confirmCreateOrder。"
      });
    })()
  `);
  return { targetId: target, ...result };
}
