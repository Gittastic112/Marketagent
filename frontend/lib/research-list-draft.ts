export type ListDraft = { id: number | null; version: number; name: string; companyIds: number[] };

export function readListDraft(raw: string): ListDraft {
  const draft = JSON.parse(raw) as ListDraft;
  if (!draft || (draft.id !== null && (!Number.isSafeInteger(draft.id) || draft.id <= 0))
    || !Number.isSafeInteger(draft.version) || (draft.id === null ? draft.version !== 0 : draft.version < 1)
    || typeof draft.name !== "string" || draft.name.length > 100
    || !Array.isArray(draft.companyIds) || draft.companyIds.length > 500
    || draft.companyIds.some(id => !Number.isSafeInteger(id) || id <= 0)
    || new Set(draft.companyIds).size !== draft.companyIds.length) {
    throw new Error("Invalid list draft.");
  }
  return draft;
}

export function moveMember(ids: number[], from: number, distance: -1 | 1) {
  const to = from + distance;
  if (from < 0 || from >= ids.length || to < 0 || to >= ids.length) return ids;
  const result = ids.slice();
  [result[from], result[to]] = [result[to], result[from]];
  return result;
}
