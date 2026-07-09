import { URL } from "node:url";

export function buildReleaseRows(releaseListData) {
  const data = releaseListData?.data ?? releaseListData ?? {};
  const releases = Array.isArray(data.releases) ? data.releases : [];
  const releaseById = new Map(releases.map((release) => [String(release.id), release]));
  const releaseMediaObj = data.releaseMediaObj || {};
  const rows = [];

  for (const [releaseId, mediaGroup] of Object.entries(releaseMediaObj)) {
    const release = releaseById.get(String(releaseId)) || {};
    const mediaRows = Array.isArray(mediaGroup?.rmArr) ? mediaGroup.rmArr : [];
    for (const media of mediaRows) {
      const link = String(media.link || "").trim();
      rows.push({
        uniqueKey: `${release.autoId || releaseId}-${media.id || ""}`,
        releaseId,
        autoId: String(release.autoId || ""),
        title: String(release.title || ""),
        releaseState: String(release.stateStr || ""),
        releaseTime: String(media.releaseTime || release.releaseTime || ""),
        mediaId: media.id ?? "",
        mediaType: media.mediaType ?? "",
        mediaTypeStr: String(media.mediaTypeStr || ""),
        mediaName: String(media.mediaName || ""),
        mediaPrice: Number(media.mediaPrice || 0),
        mediaState: String(media.mState || ""),
        link,
        normalizedLink: normalizeUrl(link),
        domain: domainOf(link),
        linkAt: String(media.linkAt || ""),
        refuseMsg: String(media.refuseMsg || ""),
        isPublished: Boolean(link) && String(media.mState || "").includes("出稿")
      });
    }
  }

  return rows;
}

export function publishedUrlRows(releaseListData) {
  return buildReleaseRows(releaseListData).filter((row) => row.isPublished);
}

export function normalizeUrl(rawUrl) {
  if (!rawUrl) return "";
  try {
    const url = new URL(rawUrl);
    url.hash = "";
    url.search = "";
    url.hostname = url.hostname.toLowerCase();
    return url.toString().replace(/\/$/, "");
  } catch {
    return String(rawUrl).trim();
  }
}

export function domainOf(rawUrl) {
  if (!rawUrl) return "";
  try {
    return new URL(rawUrl).hostname.toLowerCase();
  } catch {
    return "";
  }
}
