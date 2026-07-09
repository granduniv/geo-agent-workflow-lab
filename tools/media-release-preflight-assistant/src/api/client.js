import { endpoints } from "./endpoints.js";
import { getApiConfig, assertSecrets } from "../config.js";
import { maskObject } from "../core/mask.js";

function normalizeBaseUrl(baseUrl) {
  return baseUrl.replace(/\/+$/, "");
}

function encodeForm(payload) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(payload)) {
    if (value === undefined || value === null) continue;
    if (typeof value === "object") {
      params.set(key, JSON.stringify(value));
    } else {
      params.set(key, String(value));
    }
  }
  return params;
}

export class MjqishiClient {
  constructor(config = getApiConfig(), fetchImpl = globalThis.fetch) {
    this.config = config;
    this.fetchImpl = fetchImpl;
  }

  async request(endpointName, payload = {}, options = {}) {
    assertSecrets(this.config);
    const endpoint = endpoints[endpointName];
    if (!endpoint) throw new Error(`未知 API：${endpointName}`);

    const method = (options.method || this.config.method || "POST").toUpperCase();
    const bodyType = options.bodyType || "form";
    const requestPayload = {
      accessKey: this.config.accessKey,
      secretKey: this.config.secretKey,
      ...payload
    };
    const url = new URL(`${normalizeBaseUrl(this.config.baseUrl)}${endpoint}`);
    const init = { method, headers: {} };

    if (method === "GET") {
      for (const [key, value] of encodeForm(requestPayload).entries()) {
        url.searchParams.set(key, value);
      }
    } else if (bodyType === "json") {
      init.headers["content-type"] = "application/json;charset=UTF-8";
      init.body = JSON.stringify(requestPayload);
    } else {
      init.headers["content-type"] = "application/x-www-form-urlencoded;charset=UTF-8";
      init.body = encodeForm(requestPayload);
    }

    const response = await this.fetchImpl(url, init);
    const text = await response.text();
    let data;
    try {
      data = JSON.parse(text);
    } catch {
      data = { raw: text };
    }

    return {
      ok: response.ok,
      status: response.status,
      endpointName,
      request: maskObject(requestPayload),
      data: maskObject(data)
    };
  }

  mediaClass() {
    return this.request("mediaClass");
  }

  money() {
    return this.request("money");
  }

  mediaList(params) {
    return this.request("mediaList", params);
  }

  confirmMedia(selectMedias) {
    return this.request("confirmMedia", { selectMedias }, { bodyType: "json" });
  }

  create(autoId, title, content) {
    return this.request("create", { autoId, title, content });
  }

  allInfo(autoId) {
    return this.request("allInfo", { autoId });
  }

  releaseList(params = {}) {
    return this.request("releaseList", params);
  }

  payRelease(autoId, requirements = 0, releaseTime = "") {
    return this.request("payRelease", { autoId, requirements, releaseTime });
  }

  deleteMedia(autoId, mId) {
    return this.request("deleteMedia", { autoId, mId });
  }
}
