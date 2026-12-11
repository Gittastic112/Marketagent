"use client";

import { EvaluationWorkspace } from "@/components/evaluation-workspace";
import { BriefEvaluationPanel } from "@/components/brief-evaluation-panel";
import { PageHeader } from "@/components/page";
import { getEvaluationHistory, type AiEvaluationRun } from "@/lib/api/ai-evaluation";
import type { EvaluationRun } from "@/lib/api/evaluation";
import { useLatestResource } from "@/lib/use-latest-resource";

export default function EvaluationsPage() {
  const history = useLatestResource(getEvaluationHistory);
  return <>
    <PageHeader eyebrow="Research quality" title="Evaluations" />
    {history.status === "loading" && <p role="status">Loading saved evaluation history…</p>}
    {history.status === "error" && <p role="alert">Saved evaluation history is unavailable.{" "}
      <button type="button" onClick={() => void history.reload().catch(() => {})}>Retry saved history</button>
    </p>}
    <EvaluationWorkspace savedRuns={history.data?.filter((row): row is EvaluationRun => row.evaluation_type === "financial_extraction") ?? null} />
    <BriefEvaluationPanel savedRuns={history.data?.filter((row): row is AiEvaluationRun => row.evaluation_type === "brief_source_ai") ?? null} />
  </>;
}
