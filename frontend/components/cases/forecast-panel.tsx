import {useCallback,useState} from "react";
import {getCasePrice,type Snapshot} from "@/lib/api/cases";
import {useLatestResource} from "@/lib/use-latest-resource";
import {activeClaims} from "./claim-panel";
import {CaseForm,Field,Select,type EditProps,number,text} from "./case-form";

const fields=[["growth_shift","Annual growth shift"],["target_operating_margin","Target operating margin"],
  ["tax_rate","Tax rate"],["sales_to_capital_ratio","Sales to capital"],["diluted_shares","Diluted shares"],
  ["wacc_start","Initial WACC"],["wacc_terminal","Terminal WACC"],["terminal_growth_rate","Terminal growth"],
  ["cash","Conditional cash"],["debt","Conditional debt"]];
type Projection={hold:string|null;per_share:number;terminal_fraction:number;
  warnings?:{message:string}[];years:{year_index:number;revenue:number;fcff:number;reinvestment:number;ebit:number}[]};
export function ForecastResult({data}:{data:Snapshot}){
  const paths=data.paths as Record<string,Projection>;
  const peers=data.peers as {status:string;median_pe?:number;reasons:string[]};
  return <>
    <h3>Estimate · {String(data.currency)} per diluted share · {String(data.as_of)}</h3>
    <p>Failure path · {String(data.failure)}</p>
    <div className="case-grid" aria-label="Valuation estimates">
    {Object.entries(paths).map(([name,p])=><article key={name}>
      <strong>{name} · {p.hold??p.per_share.toFixed(2)}</strong>
      {!p.hold&&<details><summary>Terminal value · {(100*p.terminal_fraction).toFixed(1)}% of enterprise value</summary>
        {p.years.map(y=><p key={y.year_index}>Year {y.year_index} · Revenue {y.revenue.toLocaleString()} · Operating profit {y.ebit.toLocaleString()} · Investment {y.reinvestment.toLocaleString()} · FCFF {y.fcff.toLocaleString()}</p>)}
      </details>}
      {p.warnings?.map((w,i)=><p key={i}>{w.message}</p>)}
    </article>)}
    </div>
    <p>Published peers · {peers.median_pe??peers.reasons?.join(" ")??"Unavailable"}</p>
    <p>Guidance and licensed consensus unavailable here. Each implied value changes one saved assumption.</p>
    {(data.reverse as unknown[]).length>0&&<table><caption>One assumption at a time</caption>
      <thead><tr><th>Driver</th><th>Saved</th><th>Implied by price</th></tr></thead>
      <tbody>{(data.reverse as {target_parameter:string;converged:boolean;implied_value?:number;original_value?:number}[]).map(r=>
        <tr key={r.target_parameter}><td>{r.target_parameter}</td><td>{r.original_value??"Unknown"}</td><td>{r.converged?r.implied_value:"No supported solution"}</td></tr>)}</tbody>
    </table>}
  </>;
}
function CloseChoice({id}:{id:string}){
  const price=useLatestResource(useCallback(()=>getCasePrice(id),[id]));
  return price.data?.price_id?<Select name="price_id" label="Reverse DCF close (optional)" optional options={[[String(price.data.price_id),
    price.data.as_of+" · "+price.data.price+" "+price.data.currency+" "+price.data.ticker]]}/>:
    <p role="status">Reverse DCF · {price.data?.status??(price.status==="loading"?"Checking local closes…":"Unavailable")}
      {price.status!=="loading"&&<button type="button" onClick={()=>void price.reload().catch(()=>{})}>Check again</button>}</p>;
}
function ForecastForm(props:EditProps){
  const {item,desk}=props;
  const [checking,setChecking]=useState(false);
  return <CaseForm {...props} label="forecast" build={f=>({kind:"forecast",version:number(f,"version"),claim:number(f,"claim"),
    price_id:number(f,"price_id"),reason:text(f,"reason"),failure:text(f,"failure"),
    ...Object.fromEntries(["central","stress","favorable"].map(k=>[k,Object.fromEntries(fields.map(([field])=>[field,number(f,k+field)]))]))
  })} render={data=><ForecastResult data={data}/>}>
    <Select label="Base model" name="version" options={(desk?.versions??[]).map(v=>[String(v.id),v.scenario+" · #"+v.id+" · "+v.saved.slice(0,10)])}/>
    <Select label="Tested claim (optional)" name="claim" optional options={activeClaims(item.history).map(c=>[String(c.revision),String(c.thesis)])}/>
    {checking?<CloseChoice id={item.id}/>:<button type="button" className="secondary-button" onClick={()=>setChecking(true)}>Check the latest close for reverse DCF</button>}
    <Field name="reason" label="Why should these drivers differ from history?"/>
    <Field name="failure" label="How could the business or funding fail?"/>
    <p>Enter rates as decimals. A −0.02 shift removes two percentage points each year. Blank fields keep the saved value. Specify changes for both alternatives.</p>
    {["central","stress","favorable"].map(k=><details key={k}><summary>{k} path</summary>
      {fields.map(([field,label])=><Field key={field} type="number" label={k+" · "+label} name={k+field} optional/>)}</details>)}
  </CaseForm>;
}
export function ForecastPanel(props:EditProps){
  const [open,setOpen]=useState(false);
  return <details onToggle={e=>setOpen(e.currentTarget.open)}><summary>Forecasts and valuation</summary>
    {open&&<>
    {props.desk?.versions.length?<ForecastForm {...props}/>:<p>Save a supported model version first. <a href={"/companies/"+props.item.company_id+"/valuation"}>Open valuation</a></p>}
    {props.item.history.filter(x=>x.kind==="forecast").reverse().map(f=><details key={f.revision}>
      <summary>Forecast #{f.revision} · model version {String(f.version)}</summary><p>{f.reason}</p><ForecastResult data={f}/></details>)}
    </>}
  </details>;
}
