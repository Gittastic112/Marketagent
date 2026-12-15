import Link from "next/link";
import { serverFetchApiResponse } from "@/lib/server-api";
import { researchReturn } from "@/lib/research-return";
import { isDay, validId, workspaceUrl } from "@/lib/workspace-context";
import type {Workspace} from "@/lib/api/workspace";
import { ResearchDesk } from "@/components/research/research-desk";

type Route = Partial<Record<"company_id"|"on"|"portfolio_id"|"version"|"source"|"return_to"|"filter"|"note",string>>;
type Issuer={id:number;ticker:string;name:string};
type Book={id:number;name:string};
export const dynamic="force-dynamic";

export default async function WorkspacePage({searchParams}:{searchParams:Promise<Route>}){
  const raw=await searchParams;
  const q=raw.portfolio_id===""?{...raw,portfolio_id:undefined}:raw;
  const today=new Date().toISOString().slice(0,10);
  const on=q.on??today;
  const back=researchReturn(q.return_to)??"/";
  if(Object.values(q).some(value=>value!==undefined&&typeof value!=="string")||!isDay(on)||on>today||
    [q.version,q.company_id,q.portfolio_id,q.note].some(value=>value!==undefined&&!validId(value))){
    return <p role="alert">Invalid date or link. <Link href={back}>Return to Today</Link></p>;
  }
  const [companies,books]=await Promise.all([
    serverFetchApiResponse<Issuer[]>("/companies"),serverFetchApiResponse<Book[]>("/portfolios")
  ]);
  const company=q.company_id?Number(q.company_id):companies.data?.[0]?.id;
  if(!companies.data)return <p role="alert">Company list unavailable. Check the connection or sign in again.</p>;
  if(!company)return <p>Start by <Link href="/companies">adding a company</Link> and a dated source.</p>;
  const params=new URLSearchParams({on});
  if(q.version)params.set("version",q.version);
  if(q.portfolio_id)params.set("portfolio_id",q.portfolio_id);
  const result=await serverFetchApiResponse<Workspace>("/workspace/"+company+"?"+params);
  const w=result.data;
  const current=companies.data.find(c=>c.id===company);
  return <div className="research-flow">
    <nav className="research-trail" aria-label="Breadcrumb">
      <Link href={back}>{back.startsWith("/portfolio/")?"Portfolio":"Today"}</Link><span>/</span>
      <span>Research workspace</span><span>/</span><strong aria-current="page">{current?.ticker??"Unavailable"} · {on} UTC</strong>
    </nav>
    <div className="research-bar">
      <div><p className="eyebrow">Dated research</p><h1>{current?.name??"Research workspace"}</h1></div>
      <form method="get" className="research-filters" aria-label="Research context">
        <input type="hidden" name="return_to" value={back}/>
        <label>Company<select defaultValue={company} name="company_id">
          {companies.data.map(c=><option key={c.id} value={c.id}>{c.ticker} · {c.name}</option>)}
        </select></label>
        <label>Research date<input type="date" name="on" required max={today} defaultValue={on}/></label>
        {books.data?.length?<label>Portfolio<select name="portfolio_id" defaultValue={q.portfolio_id??""}>
          <option value="">No portfolio</option>
          {books.data.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}
        </select></label>:null}
        <button className="secondary-button" type="submit">Apply</button>
      </form>
    </div>
    {!books.data&&<p role="alert">Portfolio choices unavailable.</p>}
    {!w?<p role="alert">Workspace unavailable for this date or version. Check the connection and ownership.{" "}
      <Link href={workspaceUrl({company_id:company,return_to:back})}>Open latest context</Link></p>:
      <ResearchDesk key={[company,on,w.model?.id,w.portfolio?.id,q.note,q.source].join(":")} data={w}
        source={q.source} filter={q.filter} initialNote={Number(q.note)||undefined} back={back}/>}
  </div>;
}
