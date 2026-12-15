import Link from "next/link";
import {SourceBody} from "@/components/research/source-drawer";
import {serverFetchApiResponse} from "@/lib/server-api";
import type {Citation} from "@/lib/api/workspace";
import {isDay,isSource,validId,workspaceUrl} from "@/lib/workspace-context";

export default async function SourcePage({searchParams}:{searchParams:Promise<Record<string,string>>}){
  const {company_id,source,on,expected,back}=await searchParams;
  if(!validId(company_id)||!isSource(source)||on&&!isDay(on))
    return <p role="alert">Invalid reference. <Link href="/">Today</Link></p>;
  const result=await serverFetchApiResponse<Citation>("/workspace/"+company_id+"/source/"+source+(on?"?on="+on:""));
  const old=new URLSearchParams(typeof back==="string"&&back.startsWith("/research/workspace?")?back.split("?")[1]:"");
  const href=workspaceUrl({company_id:Number(company_id),on,source,version:Number(old.get("version")),
    portfolio_id:Number(old.get("portfolio_id")),filter:old.get("filter")??undefined,
    note:Number(old.get("note")),return_to:old.get("return_to")??undefined});
  return <div className="research-flow">
    <Link className="research-inspect" href={href}>← Return to workspace</Link>
    <h1>Source evidence</h1>
    {!result.data?<p role="alert">Source unavailable for this date or account.</p>:
      expected&&expected!==result.data.fingerprint?<p role="alert">Source changed. This version cannot verify the earlier citation.</p>:
      <SourceBody card={result.data} on={on}/>}
  </div>;
}
