import Link from "next/link";
import {serverFetchApiResponse} from "@/lib/server-api";
import type {CaseFile,Catalog} from "@/lib/api/cases";
import type {Workspace} from "@/lib/api/workspace";
import type {ResearchListPage} from "@/lib/api/research-lists";
import {Editor,Ideas} from "@/components/cases/case-editor";
import {researchReturn} from "@/lib/research-return";
import "./cases.css";

export const dynamic="force-dynamic";
export default async function Cases({searchParams}:{searchParams:Promise<{id?:string;return_to?:string}>}){
  const {id,return_to}=await searchParams;
  if(id&&(typeof id!=="string"||!/^[a-f0-9-]{36}$/.test(id)))return <Link href="/cases">Invalid case. Return to ideas</Link>;
  const [catalog,lists,file]=await Promise.all([serverFetchApiResponse<Catalog>("/cases?choices=true"),
    serverFetchApiResponse<ResearchListPage>("/api/research-lists?limit=100"),id?serverFetchApiResponse<CaseFile>("/cases/"+id):null]);
  const item=file?.data;
  if(!catalog.data||id&&!item)return <p role="alert">Case unavailable. Check access or <a href={id?"/cases?id="+id:"/cases"}>retry</a>.</p>;
  const desk=item?.company_id?(await serverFetchApiResponse<Workspace>("/workspace/"+item.company_id+
    (item.portfolio_id?"?portfolio_id="+item.portfolio_id:""))).data:null;
  const shared={catalog:catalog.data,lists:lists.data?.items??[]};
  return <div className="case-page">
    <nav><Link href={researchReturn(return_to)??"/"}>Back to Today</Link> · Private research · No trades or external checks</nav>
    {!lists.data&&<p role="alert">Research lists unavailable.</p>}
    {item?<Editor key={item.id+":"+item.revision} initial={item} desk={desk} {...shared}/>:<><h1>Investment cases</h1><Ideas {...shared}/></>}
  </div>;
}
