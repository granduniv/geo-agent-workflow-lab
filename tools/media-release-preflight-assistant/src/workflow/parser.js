const provinceWords = [
  "北京",
  "上海",
  "天津",
  "重庆",
  "广东",
  "山东",
  "江苏",
  "浙江",
  "四川",
  "福建",
  "河南",
  "河北",
  "湖南",
  "湖北",
  "安徽",
  "江西",
  "广西",
  "云南",
  "贵州",
  "陕西",
  "山西",
  "辽宁",
  "吉林",
  "黑龙江",
  "海南",
  "甘肃",
  "青海",
  "宁夏",
  "新疆",
  "西藏",
  "内蒙古"
];

export function parseTaskText(text) {
  const task = {
    rawText: text,
    companyName: extractAfter(text, /企业名(?:是|为)?([^，,。；;\s]+)/),
    budget: extractNumber(text, /预算\s*(?:不超过|以内|上限)?\s*(\d+)/),
    mediaCount: extractNumber(text, /选\s*(\d+)\s*个/),
    region: provinceWords.find((word) => text.includes(word)) || "",
    keyword: inferKeyword(text),
    stopBeforeRelease: /停在|不要支付|不要发布|发布前/.test(text)
  };
  return task;
}

function extractAfter(text, pattern) {
  const match = text.match(pattern);
  return match ? match[1] : "";
}

function extractNumber(text, pattern) {
  const match = text.match(pattern);
  return match ? Number(match[1]) : undefined;
}

function inferKeyword(text) {
  if (/家装|装修|装饰/.test(text)) return "家装";
  if (/汽车|车灯|透镜/.test(text)) return "汽车";
  if (/招商|加盟/.test(text)) return "招商";
  return "";
}
