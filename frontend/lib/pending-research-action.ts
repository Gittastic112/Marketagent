import { ApiError } from "./api/contract.ts";

// Store fingerprints and UUIDs per tab. Each endpoint binds the key to the owner.
const fallback = new Map<string, string>();
type PendingAction = "source-job" | "preset-replay" | "portfolio-run";

async function storageKey(operation: PendingAction, identity: string): Promise<string> {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(identity));
  const fingerprint = Array.from(new Uint8Array(bytes), byte => byte.toString(16).padStart(2, "0")).join("");
  return `marketagent:pending:${operation}:${fingerprint}`;
}

function forget(name: string, completedKey: string) {
  if (fallback.get(name) === completedKey) fallback.delete(name);
  try {
    if (sessionStorage.getItem(name) === completedKey) sessionStorage.removeItem(name);
  } catch { /* Tab storage may be unavailable. */ }
}

export async function runPendingResearchAction<T>(
  operation: PendingAction, identity: string, submit: (key: string) => Promise<T>,
): Promise<T> {
  const name = await storageKey(operation, identity);
  let key = fallback.get(name);
  try { key = sessionStorage.getItem(name) ?? key; } catch { /* Use in-memory recovery. */ }
  if (!key) key = crypto.randomUUID();
  fallback.set(name, key);
  try { sessionStorage.setItem(name, key); } catch { /* Use in-memory recovery. */ }
  try {
    const result = await submit(key);
    forget(name, key);
    return result;
  } catch (error) {
    if (error instanceof ApiError) {
      const uncertain = [408, 425, 429].includes(error.status) || error.code === "RESEARCH_REPLAY_IN_PROGRESS";
      const rejected = error.status >= 400 && error.status < 500;
      const recordedFailure = operation === "preset-replay" && error.status >= 500 && !!error.processingRunId;
      if (!uncertain && (rejected || recordedFailure)) forget(name, key);
    }
    throw error;
  }
}
