export async function checkLinks(links, fetchImpl = globalThis.fetch) {
  const results = [];
  for (const link of links) {
    try {
      const response = await fetchImpl(link, { method: "HEAD", redirect: "follow" });
      results.push({ link, ok: response.ok, status: response.status });
    } catch (error) {
      results.push({ link, ok: false, error: error.message });
    }
  }
  return results;
}
