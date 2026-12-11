import type { ValuationMemoResponse } from "./api/ai.ts";
import { sourceLink } from "./source-link.ts";

export type MemoSelection = {
  valuationId: number;
  assumptionSetId: number;
  scenario: string;
  assumptionsUpdatedAt: string;
  outputId?: number;
};

/** Include the saved update and calculation identity, not unsaved form values. */
export function memoSessionKey(selection: MemoSelection): string {
  return JSON.stringify(selection);
}

function sameTimestamp(left: string, right: string): boolean {
  if (left === right) return true;
  const parsed = Date.parse(left);
  const submillis = (value: string) => (/\.([0-9]+)(?:Z|[+-][0-9:]+)?$/.exec(value)?.[1] ?? "").slice(3).replace(/0+$/, "");
  return Number.isFinite(parsed) && parsed === Date.parse(right) && submillis(left) === submillis(right);
}

/** Legacy content stays visibly unverified; known mismatched evidence is withheld. */
export function memoBasisError(memo: ValuationMemoResponse, selected: MemoSelection): string | null {
  if (!memo.memo_markdown || !memo.evidence) return null;
  const basis = memo.evidence;
  if (basis.valuation_model_id !== selected.valuationId || basis.assumption_set_id !== selected.assumptionSetId
      || basis.scenario !== selected.scenario) {
    return "The returned memo belongs to a different saved model or scenario. Reload the selected memo.";
  }
  if (basis.assumptions_updated_at && !sameTimestamp(basis.assumptions_updated_at, selected.assumptionsUpdatedAt)) {
    return "The returned memo describes an earlier saved update. Generate a memo for the selected saved version.";
  }
  if (selected.outputId !== undefined && basis.output_id != null && basis.output_id !== selected.outputId) {
    return "The returned memo describes a different saved calculation. Reload the selected saved version.";
  }
  return null;
}

export async function verifyMemoText(memo: ValuationMemoResponse): Promise<ValuationMemoResponse> {
  const expected = memo.evidence?.memo_text_sha256;
  if (expected == null) return memo; // Legacy editions identify the absence of a generation fingerprint.
  if (typeof memo.memo_markdown !== "string" || !/^[a-f0-9]{64}$/.test(expected) || !globalThis.crypto?.subtle) {
    throw new Error("The saved memo text could not be verified against its generation receipt.");
  }
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(memo.memo_markdown));
  const actual = Array.from(new Uint8Array(bytes), byte => byte.toString(16).padStart(2, "0")).join("");
  if (actual !== expected) throw new Error("The returned memo text differs from its generation receipt.");
  return memo;
}

export function memoSourceAnchor(prefix: string, index: number): string {
  return `${prefix}-source-${index + 1}`;
}

/** Generated content may link to declared source anchors or safe external HTTP(S) URLs only. */
export function memoLink(href: string | undefined, sourceIds: readonly string[], prefix: string, failedSources: readonly string[] = []): string | null {
  if (!href) return null;
  for (let index = 0; index < sourceIds.length; index++) {
    const anchor = `#${memoSourceAnchor(prefix, index)}`;
    if (href === anchor || href === `source_id:${sourceIds[index]}`) return failedSources.includes(sourceIds[index]) ? null : anchor;
  }
  return sourceLink(href);
}

/** Export identity comes exclusively from the displayed artifact, never current controls. */
export function valuationMemoExport(memo: ValuationMemoResponse) {
  const evidence = memo.evidence;
  const positiveId = (value: unknown) => typeof value === "number" && Number.isSafeInteger(value) && value > 0 ? value : "unverified";
  const outputId = positiveId(evidence?.ai_output_id ?? memo.ai_output_id);
  const filename = `valuation-${positiveId(evidence?.valuation_model_id)}-assumptions-${positiveId(evidence?.assumption_set_id)}-memo-${outputId}.md`;
  const isMock = Boolean(evidence?.is_mock || memo.is_mock);
  const content = `# Valuation memo\n\n**AI Interpretation${isMock ? " · Mock Data" : ""}**\n\nInterpretation quality is not evaluated. Source references do not establish financial correctness.\n\n## Saved evidence\n\n\`\`\`json\n${JSON.stringify(evidence ?? { status: "legacy_unverified", ai_output_id: memo.ai_output_id ?? null }, null, 2)}\n\`\`\`\n\n## Memo\n\n${memo.memo_markdown ?? ""}\n`;
  return { filename, content, mimeType: "text/markdown;charset=utf-8" };
}
