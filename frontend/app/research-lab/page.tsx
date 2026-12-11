import { PageHeader } from "@/components/page";
import { ResearchWorkbench } from "@/components/research-lab/research-workbench";
import { SourceAdapterPanel } from "@/components/research-lab/source-adapter-panel";
import { MarketAdapterPanel } from "@/components/research-lab/market-adapter-panel";
import { MarketEvidencePanel } from "@/components/research-lab/market-evidence-panel";
import { IdentityHistoryPanel } from "@/components/research-lab/identity-history-panel";
import { SourceJobsPanel } from "@/components/research-lab/source-jobs-panel";

export default async function ResearchLabPage({searchParams}: {searchParams:Promise<{portfolio_id?:string; start?:string; end?:string; known_at?:string}>}) {
  const {portfolio_id,start,end,known_at} = await searchParams;
  return <>
    <PageHeader eyebrow="Research tools" title="Research Lab" description="Run explicit allocation scenarios, rebalancing experiments, return reports and reference-based peer discovery." />
    <ResearchWorkbench initialSelection={{id:portfolio_id && /^\d+$/.test(portfolio_id) ? portfolio_id : undefined,start,end,knownAt:known_at}} />
    <div className="research-lab-workbench"><SourceAdapterPanel /><MarketAdapterPanel /><MarketEvidencePanel /><IdentityHistoryPanel /><SourceJobsPanel /></div>
  </>;
}
