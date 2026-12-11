import Link from "next/link";
import { priceChartRange, researchReturn, withResearchReturn } from "@/lib/research-return";
import {portfolioDate} from "@/lib/portfolio-period";

export type ChartReturnQuery = {price_series?: string | string[]; price_date?: string | string[]; note_id?: string | string[]; pin?: string | string[]; return_to?: string | string[]; price_range?: string | string[]};

export function ResearchOriginLink({origin}:{origin:string | null}) {
  return origin && <Link href={origin}>{origin.startsWith("/portfolio/") ? "Return to holdings" : "Return to Today"}</Link>;
}

export function ChartReturnLinks({companyId,query,sourceDate}:{companyId:number|null|undefined;query:ChartReturnQuery;sourceDate?:string|null}) {
  const {price_series:series,price_date:day,note_id:note,pin}=query;
  const origin = researchReturn(query.return_to);
  const range = priceChartRange(query.price_range);
  if (!companyId || typeof series!=="string" || !/^[a-f0-9]{64}$/.test(series) || typeof day!=="string" || !portfolioDate(day)) {
    const published=portfolioDate(sourceDate?.slice(0,10));
    return origin && <nav aria-label="Research navigation" className="button-row">
      <ResearchOriginLink origin={origin} />
      {companyId && published && <Link href={withResearchReturn(`/companies/${companyId}?price_date=${published}#price-history`,origin)}>Inspect price history for the source date</Link>}
    </nav>;
  }
  const params=new URLSearchParams({price_series:series,price_date:day});
  const selected=typeof note==="string" && /^[1-9]\d*$/.test(note) ? note : null;
  if(selected){params.set("thesis",selected);if(typeof pin==="string" && /^[1-9]\d*$/.test(pin))params.set("pin",pin);}
  return <nav aria-label="Return to chart research" className="button-row">
    <Link href={withResearchReturn(`/companies/${companyId}?${params}#price-history`,origin,range)}>Return to selected close</Link>
    {selected && <Link href={withResearchReturn(`/thesis-notes/${selected}#${params.has("pin") ? "price-pin-"+pin : "price-pins"}`,origin,range)}>Open selected thesis</Link>}
    <ResearchOriginLink origin={origin} />
  </nav>;
}
