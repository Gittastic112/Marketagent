import {ErrorState} from "@/components/page";
import {serverFetchApiResponse} from "@/lib/server-api";
import {portfolioDate} from "@/lib/portfolio-period";
import type {SessionClose} from "@/lib/api/portfolio-close";
import {SessionClosePanel} from "./session-close";

export async function SessionCloseView({id,query}:{id:number;query:Record<string,string|string[]|undefined>}) {
  const session=portfolioDate(query.session)||new Date().toISOString().slice(0,10);
  const basis=query.basis==="total_return"?"total_return":"price";
  const params=new URLSearchParams({session,basis});
  const cutoff=typeof query.cutoff==="string"?query.cutoff:"";
  const invalid=!!((query.session&&!portfolioDate(query.session))||(cutoff&&!/^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(cutoff)));
  if(cutoff) params.set("cutoff",cutoff+":00Z");
  const response=invalid?null:await serverFetchApiResponse<SessionClose>("/portfolios/"+id+"/close?"+params);
  return <>
    <form className="flex gap-3 items-end" key={params.toString()}>
      <input type="hidden" name="tab" value="close"/>
      <label>Session<input type="date" name="session" defaultValue={session} required className="block border rounded-md bg-background p-2"/></label>
      <label>Known by UTC · blank for now<input type="datetime-local" name="cutoff" defaultValue={cutoff} className="block border rounded-md bg-background p-2"/></label>
      <label>Benchmark basis<select name="basis" className="block border rounded-md bg-background p-2" defaultValue={basis}>
        <option value="price">Price return</option><option value="total_return">Total return</option></select></label>
      <button className="secondary-button">Preview close</button>
    </form>
    {invalid?<p role="alert">Check the session and cutoff.</p>:response?.data?
      <SessionClosePanel key={response.data.fingerprint} id={id} report={response.data}/>:
      <ErrorState message="Close unavailable. Check the session, cutoff and connection." errors={response?.errors??[]}/>}
  </>;
}
