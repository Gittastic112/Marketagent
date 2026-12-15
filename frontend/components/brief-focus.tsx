"use client";

import { useState } from "react";
import { LearningPanel, RateEvent } from "@/components/relevance";
import Link from "next/link";
import type { BriefFocus } from "@/lib/api/daily-brief";

export function BriefFocusPanel({report, portfolio}: {report: BriefFocus | null; portfolio?: string}) {
  const [showAll, setShowAll] = useState(false);
  if (!report || !Array.isArray(report.events)) return <p role="status">Your personal brief is unavailable. Reload to retry.</p>;
  const items=report.events;
  const visible = showAll ? items : items.slice(0,5);
  const range = report.since_review ? "Since reviewed coverage" : "First review · past seven days";
  return <section aria-label="Your research priorities" className="rounded-xl border bg-card p-4 space-y-3">
    <header>
      <h2 className="text-lg font-semibold">Your research priorities</h2>
      <p className="text-sm text-muted-foreground">{report.company_count} companies · {portfolio ? "Selected holdings" : "Holdings, active theses and research lists"} · Checked {new Date(report.as_of).toLocaleString("en-US",{timeZone:"America/New_York"})} ET</p>
      {portfolio && <Link className="underline text-sm" href="/daily-brief">Include all my research</Link>}
    </header>
    {!report.company_count ? <p>Start from a <Link className="underline" href="/companies">company</Link> and add it to a research list, thesis or portfolio.</p> :
      <div className="grid gap-5 md:grid-cols-2 text-sm">
        <div>
          <h3 className="font-semibold">Developments · {visible.length} of {report.event_count}</h3>
          <p className="text-muted-foreground">{range} from {report.window_start.slice(0,10)} · Recorded priority 50 or higher</p>
          <LearningPanel report={report} portfolio={portfolio} visible={visible.map(i=>i.id)}/>
          {!report.event_count && <p className="mt-2">No qualifying events recorded in this window.</p>}
          <ul className="divide-y">{visible.map(event => <li key={event.id} className="py-3 break-words">
            <Link className="font-medium underline" href={event.href}>{event.ticker} · {event.title}</Link>
            <p>{event.reasons.join(" · ")} · Priority {event.priority}</p>
            {report.personalized && event.effect && <p className="text-muted-foreground">Estimate · {event.effect}</p>}
            <RateEvent eventId={event.id} portfolio={portfolio} decision={event}/>
            {event.alert_id && <Link className="underline" href={"/alerts#quick-review-"+event.alert_id}>Rate linked alert</Link>}
            <p className="text-muted-foreground">{event.claim_type} · Recorded {event.recorded_at.slice(0,10)}</p>
          </li>)}</ul>
          {items.length > 5 && <button type="button" className="secondary-button" onClick={()=>setShowAll(!showAll)}>
            {showAll ? "Show top five" : "Show "+items.length+" developments"}
          </button>}
          {report.event_count > items.length && <p>Ranking covers the first 100 by source priority.</p>}
        </div>
        <div>
          <h3 className="font-semibold">Outstanding reviews · {report.decisions.length} of {report.decision_count}</h3>
          <p className="text-muted-foreground">Open financial records, alerts and thesis evidence across all dates</p>
          {!report.decision_count && <p className="mt-2">No open reviews in these categories.</p>}
          <ul className="divide-y">{report.decisions.map(item => <li key={item.href+item.title+item.relevant_at} className="py-3 break-words">
            <Link className="font-medium underline" href={item.href}>{item.ticker} · {item.action}</Link>
            <p>{item.title} · {item.relevant_at.slice(0,10)}</p>
          </li>)}</ul>
          <Link href={"/?review_state=needs_review"+(portfolio ? "&portfolio_id="+encodeURIComponent(portfolio) : "")+"#research-review-queue"} className="underline">Open review queue</Link>
        </div>
      </div>}
    <p className="text-xs text-muted-foreground">Calculation from stored records. This section updates on open. The saved brief keeps its original coverage.</p>
  </section>;
}
