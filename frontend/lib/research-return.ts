/** Only the holdings and filtered Today views can be research return destinations. */
export function researchReturn(value: unknown): string | null {
  if (typeof value !== "string" || value.length > 256) return null;
  if (/^\/portfolio\/[1-9]\d{0,14}$/.test(value) || value === "/") return value;
  if (!value.startsWith("/?")) return null;
  const params = new URLSearchParams(value.slice(2));
  const states = params.getAll("review_state");
  const portfolios = params.getAll("portfolio_id");
  const pages = params.getAll("review_page");
  const views = params.getAll("review_view");
  const cursors = params.getAll("review_cursor");
  const domains = params.getAll("review_domain");
  if (Array.from(params.keys()).some(key => !["review_state","portfolio_id","review_domain","review_page","review_view","review_cursor"].includes(key))
    || views.length > 1 || (views.length && !["decisions","records"].includes(views[0]))
    || cursors.length > 1 || (cursors.length && (!views.length || !/^\d{16}-[a-f0-9]{32}$/.test(cursors[0])))
    || pages.length > 1 || (pages.length && !/^[1-9]\d{0,5}$/.test(pages[0]))
    || domains.length > 1 || (domains.length && !["financial","thesis","alert","draft","source","source_failure"].includes(domains[0]))
    || states.length !== 1 || !["all", "needs_review", "waiting_for_source", "in_progress", "new_source"].includes(states[0])
    || portfolios.length > 1 || (portfolios.length && !/^[1-9]\d{0,14}$/.test(portfolios[0]))) return null;
  return "/?" + new URLSearchParams({review_state: states[0], ...(portfolios.length ? {portfolio_id: portfolios[0]} : {}),
    ...(domains.length ? {review_domain: domains[0]} : {}), ...(pages.length ? {review_page: pages[0]} : {}),
    ...(views.length ? {review_view: views[0]} : {}), ...(cursors.length ? {review_cursor: cursors[0]} : {})});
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
