import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { ErrorState } from "@/components/page";
import { MatchedReviews } from "./matched-reviews";
import { ReviewActivity } from "./review-activity";
import type { ReviewQueue, ReviewView } from "@/lib/api/review-queue";
import {workspaceUrl} from "@/lib/workspace-context";
import {withResearchReturn} from "@/lib/research-return";

const categories: Record<string,string> = {financial:"Financials", alert:"Alerts", thesis:"Thesis", draft:"Drafts", source:"Documents", source_failure:"Source issues"};
const states = { needs_review: "Needs review", waiting_for_source: "Source attempts to inspect", in_progress: "In progress", new_source: "Recently stored sources" };
const filterLabels = { needs_review: "Needs review", waiting_for_source: "Source attempts", in_progress: "In progress", new_source: "New sources" };

export function ResearchReviewQueue({ report, error, selectedState = "", selectedView, selectedDomain, portfolioId, compact = false }: {
  report: ReviewQueue | null; error?: string; selectedState?: string; selectedView?: ReviewView; selectedDomain?: string; portfolioId?: number; compact?: boolean;
}) {
  const view = report?.view ?? selectedView;
  const url = (state: string, domain?: string | null, page = 1, mode = view, cursor?: string) => "/?" + new URLSearchParams({ review_state: state || "all",
    ...(portfolioId ? { portfolio_id: String(portfolioId) } : {}), ...(domain ? {review_domain: domain} : {}),
    ...(page > 1 ? {review_page: String(page)} : {}), ...(mode ? {review_view: mode} : {}), ...(cursor ? {review_cursor: cursor} : {}) });
  const pageUrl = (n: number) => url(selectedState, report?.domain, n, view, report?.cursor ?? undefined);
  const fresh = url(selectedState, report?.domain ?? selectedDomain);
  const page = report?.page ?? 1;
  const last = report ? Math.max(1, Math.ceil((report.group_total ?? report.total) / report.limit)) : 1;
  const domains = Object.entries(report?.domain_counts ?? {}).filter(([key,n]) => n || key === report?.domain);
  const origin = compact && portfolioId ? `/portfolio/${portfolioId}` : pageUrl(page);
  return <section id={compact ? undefined : "research-review-queue"} className="panel panel-content review-queue" aria-label={compact ? "Research for these holdings" : "Research review queue"}>
    <div className="review-queue-heading"><div><span className="eyebrow">Your next steps</span>
      <h2>{compact ? "Research for these holdings" : "Continue your research"}</h2></div>
      {!compact && <Link href="/documents" className="today-text-link">Sources <ArrowUpRight size={14} aria-hidden="true" /></Link>}
    </div>
    {!report ? <><ErrorState message={error || "Review items could not be loaded. Reload to retry."} />{!compact && <a href={fresh + "#research-review-queue"}>Refresh list</a>}</> : <>
      <p className="review-queue-intro">Source updates do not change saved valuations.</p>
      {!compact && report.view && <div className="inbox-top">
        <nav aria-label="List view" className="review-queue-filters">
          <Link prefetch={false} href={url(selectedState,report.domain,1,"decisions")} aria-current={view === "decisions" ? "page" : undefined}>Review tasks</Link>
          <Link prefetch={false} href={url(selectedState,report.domain,1,"records")} aria-current={view === "records" ? "page" : undefined}>All records</Link>
        </nav>
        <strong>{report.conflict_count} conflicts · {report.domain_counts.thesis ?? 0} thesis items · {report.domain_counts.alert ?? 0} alerts</strong>
        {report.position && <a href={pageUrl(report.position.page) + "#decision-" + report.position.group_id}>Resume saved position</a>}
      </div>}
      {!compact && <nav className="review-queue-filters" aria-label="Review state">
        <Link href={url("")} aria-current={!selectedState ? "page" : undefined}>All</Link>
        {Object.entries(filterLabels).map(([state, label]) => <Link key={state} href={url(state)} aria-current={selectedState === state ? "page" : undefined}>
          {label} <span>{report.counts[state] ?? 0}</span></Link>)}
      </nav>}
      {!compact && (domains.length > 1 || report.domain) && <nav className="review-queue-filters" aria-label="Review category">
        <Link href={url(selectedState)} aria-current={!report.domain ? "page" : undefined}>All categories</Link>
        {domains.map(([key,count]) => <Link key={key} href={url(selectedState,key)} aria-current={report.domain === key ? "page" : undefined}>
          {categories[key] ?? key} <span>{count}</span></Link>)}
      </nav>}
      <p className="review-queue-count">Showing {report.returned} of {report.view === "decisions"
        ? <><strong>{report.group_total} review tasks</strong> · {report.total} records</>
        : <>{report.total} matching records{!report.view && report.truncated ? " · newest first" : ""}</>}</p>
      {report.view && <div className="inbox-summary">
        <span>Checked through {new Date(report.captured_at).toLocaleString("en-US",{timeZone:"UTC"})} UTC · {report.source_status} coverage</span>
        <span>{report.critical_count} priority entries</span>
        {report.critical_pages?.some(n => n !== page) && <details><summary>Other priority pages</summary>
          {report.critical_pages.filter(n => n !== page).map(n => <a key={n} href={pageUrl(n) + "#research-review-queue"}>Page {n} </a>)}</details>}
        <details><summary>Source gaps ({report.gaps?.length ?? 0} categories)</summary>
          <p>The cutoff covers stored records only. A source without a recorded attempt may be absent.</p>
          {report.gaps?.map(gap => <p key={gap}>{gap}</p>)}
          {report.skipped_run_ids?.map(id => <a key={id} href={"/data-health?run="+id+"#run-"+id}>Skipped run #{id} </a>)}
          <a href={url("waiting_for_source")}>Failed and partial attempts</a>{" · "}
          <a href={url("needs_review","financial",1,"records")}>Check missing financial evidence</a>
        </details>
      </div>}
      {!compact && !!report.match_batches?.length && <MatchedReviews
        key={report.cursor} fresh={fresh} batches={report.match_batches.map(batch => ({...batch,
          groupHref:pageUrl(batch.page) + "#decision-" + batch.group_id}))} />}
      {report.items.length === 0 ? <p>No matching items in the covered workflows. This does not establish complete financial coverage.</p> :
        <ul className="review-queue-list">{report.items.map((item,index) => {
          const group = report.groups?.[index];
          const next = report.groups?.[index+1];
          return <li key={item.identity} id={group && "decision-"+group.group_id} tabIndex={group ? -1 : undefined} data-priority={group?.severity} data-kind={group?.kind}>

          <div><div className="review-queue-row-meta">
            {item.company_id && <Link className="today-ticker" href={withResearchReturn(`/companies/${item.company_id}`,origin)}>{item.ticker || `Company ${item.company_id}`}</Link>}
            <span>{states[item.state as keyof typeof states] ?? item.state} · {categories[item.domain]} #{item.record_id}</span>
            {item.domain==="financial"&&item.company_id&&<Link prefetch={false} className="today-text-link"
              href={workspaceUrl({company_id:item.company_id,source:"fact."+item.record_id,portfolio_id:portfolioId,return_to:origin})}>
              Inspect in workspace</Link>}</div>
            <h3>{group && group.count > 1 ? group.count + " matching financial records" : item.title}</h3>
            <p>{group?.kind === "matches" ? "Matched retained SEC observations. Review before promotion." : item.reason}</p>
            <small><time dateTime={item.relevant_at}>{new Date(item.relevant_at).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}</time> · {item.permission_scope === "owned" ? "Your research" : "Shared source record"}</small>
            {group && <>
              {group.deferred_until && <p>Deferred until {new Date(group.deferred_until).toLocaleString()} · {group.deferred_reason}{group.severity === "critical" && " · Still pinned"}</p>}
              <details className="inbox-explanation"><summary>{group.severity === "critical" ? "Priority · " : ""}Why here?</summary>
                <p>{group.reasons.join(" · ")} · Source status {group.source_status}</p>
                {!!group.related_versions.length && <p>Metric also used in saved versions {group.related_versions.join(", ")}</p>}
                <small>{report.policy_version} · Priority describes workflow urgency only.</small>
              </details>
              {group.count > 1 && <details className="inbox-members"><summary>Inspect all {group.count} records</summary>
                {group.members.map(row => <Link prefetch={false} key={row.identity} href={withResearchReturn(row.href, origin)}>#{row.record_id} · {row.title}</Link>)}
              </details>}
              {report.cursor && report.view && <ReviewActivity id={group.group_id} deferred={!!group.deferred_until} fresh={fresh}
                context={{view:report.view, cursor:report.cursor, state:selectedState || null, domain:report.domain, portfolio_id:report.portfolio_id,
                  limit:report.limit, page, expected_version:report.activity_version ?? 0}}
                next={next ? "#decision-" + next.group_id : report.has_next ? pageUrl(page+1)+"#research-review-queue" : undefined} />}
            </>}
          </div><Link prefetch={false} className="review-queue-action" href={withResearchReturn(item.href,origin)}>{item.action}<ArrowUpRight size={14} aria-hidden="true" /></Link>
        </li>;})}</ul>}
      {!compact && (page > 1 || report.has_next) && <nav className="review-queue-filters" aria-label="Review pages">
        {page > 1 && <Link href={pageUrl(1)}>First</Link>}
        {page > 1 && <Link href={pageUrl(page-1)}>Previous</Link>}
        <span>Page {page} of {last}</span>
        {report.has_next && <Link href={pageUrl(page+1)}>Next</Link>}
        {page < last && <Link href={pageUrl(last)}>Last</Link>}
        {page > last && <Link href={pageUrl(last)}>Return to last available page</Link>}
      </nav>}
      <details className="review-queue-coverage"><summary>Coverage and ordering</summary><p>{report.basis}. Checked {new Date(report.captured_at).toLocaleString()}.</p><ul>{report.limitations.map(limit => <li key={limit}>{limit}</li>)}</ul><p>{report.view ? "Conflicts, linked metrics, thesis evidence, alerts and failed sources stay pinned. Other entries rotate by issuer and category, with holdings and older work first. Deferred items remain visible." : "Newest records first."} Open a company workspace for its full history.</p></details>
    </>}
  </section>;
}
