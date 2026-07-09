export function normalizeName(name) {
  return String(name || "")
    .replace(/（[^）]*）/g, "")
    .replace(/\([^)]*\)/g, "")
    .replace(/GEO排名可发|GEO可发|官方|首发|综合/g, "")
    .replace(/\s+/g, "")
    .trim();
}

export function sortByPrice(items) {
  return [...items].sort((a, b) => Number(a.price) - Number(b.price));
}

export function chooseBestPrice(items) {
  const valid = sortByPrice(items.filter((item) => Number.isFinite(Number(item.price))));
  return valid[0] || null;
}

