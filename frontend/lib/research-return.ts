/** Only the holdings and filtered Today views can be research return destinations. */
export function researchReturn(value: unknown): string | null {
  if (typeof value !== "string" || value.length > 120) return null;
  if (/^\/portfolio\/[1-9]\d{0,14}$/.test(value) || value === "/") return value;
  if (!value.startsWith("/?")) return null;
  const params = new URLSearchParams(value.slice(2));
  const states = params.getAll("review_state");
  const portfolios = params.getAll("portfolio_id");
  if (Array.from(params.keys()).some(key => key !== "review_state" && key !== "portfolio_id")
    || states.length !== 1 || !["all", "needs_review", "waiting_for_source", "in_progress", "new_source"].includes(states[0])
    || portfolios.length > 1 || (portfolios.length && !/^[1-9]\d{0,14}$/.test(portfolios[0]))) return null;
  return "/?" + new URLSearchParams({review_state: states[0], ...(portfolios.length ? {portfolio_id: portfolios[0]} : {})});
}

export function priceChartRange(value: unknown): number {
  return value === "30" ? 30 : value === "90" ? 90 : value === "180" ? 180 : 0;
}

export function withResearchReturn(href: string, origin: string | null, range = 0) {
  const query = new URLSearchParams();
  if (origin) query.set("return_to", origin);
  if (range) query.set("price_range", String(range));
  if (!query.size) return href;
  const [path, fragment] = href.split("#", 2);
  return path + (path.includes("?") ? "&" : "?") + query + (fragment ? "#" + fragment : "");
}

export function pinSourceLink(documentId: number, noteId: number, pinId: number | undefined,
  anchor: {key: string; date: string}, origin: string | null, range: number) {
  const params = new URLSearchParams({price_series: anchor.key, price_date: anchor.date, note_id: String(noteId)});
  if (pinId) params.set("pin", String(pinId));
  return withResearchReturn(`/documents/${documentId}/sections?${params}`, origin, range);
}
