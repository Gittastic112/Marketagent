import Link from "next/link";
import {Panel} from "@/components/page";
import {serverFetchApiResponse} from "@/lib/server-api";
import {sourceLink} from "@/lib/source-link";
import type {CompanyChoice} from "@/lib/api/companies";
import type {EvidencePassage,PassageSearch} from "@/lib/api/evidence-passages";

export type PassageParams = {mode?:string; q?:string; company_id?:string; date_from?:string; date_to?:string;
  known_at?:string; published_before?:string; source_kind?:string; record_id?:string; source_version?:string; passage?:string; page?:string; compare?:string; related?:string};
export const passageFilters = ["company_id","date_from","date_to","known_at","published_before","source_kind","record_id","source_version","page","related"] as const;

function queryFor(params:PassageParams) {
  const search = new URLSearchParams({mode:"passages"});
  if (params.q) search.set("q",params.q);
  for (const name of passageFilters) if (params[name]) search.set(name,params[name]!);
  return search;
}

function CutoffInput({name, value, label}: {name: "known_at" | "published_before"; value?: string; label: string}) {
  // Native date controls cannot retain an offset or more than millisecond precision.
  const clock = value?.match(/^(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d{1,3})?)?)(Z|[+-]\d\d:\d\d)?$/i);
  let displayed = value;
  let native = !value;
  if (clock) {
    const wallTime = new Date(clock[1] + "Z");
    const instant = new Date(clock[1] + (clock[2] || "Z"));
    if (Number.isFinite(wallTime.getTime()) && wallTime.toISOString().startsWith(clock[1])
      && instant.getUTCFullYear() >= 1 && instant.getUTCFullYear() <= 9999) {
      displayed = instant.toISOString().replace(/(?:\.000)?Z$/, "");
      native = true;
    }
  }
  return <label>{label} ({native ? "UTC" : "UTC or explicit offset"})
    <input type={native ? "datetime-local" : "text"} step={native ? "any" : undefined} name={name} defaultValue={displayed}/>
  </label>;
}
function recordHref(value:string) {
  return /^\/(?:documents|brief|daily-brief|research)(?:[/?#]|$)/.test(value) && !/[\\\u0000-\u0020]/.test(value) ? value : null;
}
function Passage({row,selected,query,compare}:{row:EvidencePassage;selected:boolean;query:URLSearchParams;compare?:string}) {
  const selection = new URLSearchParams(query);
  if (compare && compare !== row.passage_id) {
    selection.set("compare",compare);
    selection.set("passage",row.passage_id);
  } else if (!compare) selection.set("compare",row.passage_id);
  const params = new URLSearchParams(query);
  params.set("passage",row.passage_id);
  const href = recordHref(row.source_href);
  const original = sourceLink(row.source_url);
  const terms=Array.from(new Set((query.get("q")||"").toLowerCase().match(/[a-z0-9]+/g)??[]));
  const present=new Set(row.quote.toLowerCase().match(/[a-z0-9]+/g)??[]);
  const matches=terms.filter(t=>present.has(t));
  return <article className="panel search-result" style={{minWidth:0,overflowWrap:"anywhere"}}>
    <h3>{selected ? row.title : <Link href={"/search?" + params.toString()}>{row.title}</Link>}</h3>
    <p>{row.source_kind.replaceAll("_"," ")} #{row.record_id} · {row.scope} · Source date {row.source_date ?? "unavailable"}</p>
    <p>Exact terms · {matches.join(", ")||"No literal overlap"}</p>
    <blockquote>{row.quote}</blockquote><p>Characters {row.start_char} to {row.end_char}{row.page != null && <> · Page {row.page}</>}</p>
    {!selected && <Link prefetch={false} href={"/search?" + selection.toString()}>
      {compare === row.passage_id ? "Clear selection" : compare ? "Compare with selected passage" : "Select for comparison"}
    </Link>}
    {selected && <><p>Published {row.published_at ?? "at an unavailable time"} · Recorded {row.observed_at}</p><p>Source version · <code>{row.source_version}</code></p>
      <p>Source text SHA-256 · <code>{row.source_text_sha256}</code></p>
      <p>Text SHA-256 · <code>{row.text_sha256}</code></p>
      {row.text_basis === "html_visible_text_v1" && <details><summary>Original HTML location</summary><p>Characters {row.original_start_char} to {row.original_end_char}</p><p>Original span SHA-256 · <code>{row.original_span_sha256}</code></p></details>}
      {href && <Link href={href}>Open source record</Link>} {original && <a href={original} target="_blank" rel="noreferrer">Open published original</a>}</>}
  </article>;
}

export async function SourcePassageSearch({params}:{params:PassageParams}) {
  const saved = queryFor(params);
  const validId = /^(?:document|brief_source)\.[1-9]\d{0,9}\.[a-f0-9]{64}\.[a-f0-9]{64}\.\d{1,12}\.\d{1,12}$/;
  if ([params.passage,params.compare].some(id => id !== undefined && !validId.test(id))) {
    return <p role="alert">This source passage is unavailable. <Link href={"/search?" + saved}>Return to passage results</Link></p>;
  }
  if (params.passage && params.compare) {
    const ids = [params.compare,params.passage];
    const pair = await Promise.all(ids.map(id =>
      serverFetchApiResponse<EvidencePassage>("/search/evidence/passages/" + encodeURIComponent(id))));
    const valid = ids[0] !== ids[1] && pair.every((entry,i) => !entry.errors.length && entry.data?.passage_id === ids[i]);
    return <Panel title="Compare source passages">
      <Link href={"/search?" + saved}>Return to passage results</Link>
      {!valid ? <p role="alert">Both original passages must still be available and distinct.</p> : <>
        <p>Check the cited periods, units and qualifications in both originals. Similar wording can have different meanings.</p>
        <div className="triage-evidence-grid">{pair.map((entry,i) =>
          <Passage key={ids[i]} row={entry.data!} query={saved} selected/>)}</div>
      </>}
    </Panel>;
  }
  if (params.passage) {
    const result = await serverFetchApiResponse<EvidencePassage>(`/search/evidence/passages/${encodeURIComponent(params.passage)}`);
    return <Panel title="Original source passage"><Link href={"/search?" + saved.toString()}>Return to passage results</Link>
      {result.data && !result.errors.length ? <Passage row={result.data} query={saved} selected/> : <p role="alert">This source passage is unavailable.</p>}</Panel>;
  }
  const request = new URLSearchParams(saved);
  request.delete("mode");
  for (const field of ["known_at","published_before"]) {
    const value = request.get(field);
    if (value && /^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?$/.test(value)) request.set(field,value + "Z");
  }
  const [result, choices] = await Promise.all([
    params.q && params.q.trim().length >= 2 ? serverFetchApiResponse<PassageSearch>("/search/evidence/passages?" + request.toString()) : null,
    serverFetchApiResponse<CompanyChoice[]>("/companies/choices"),
  ]);
  const companies = Array.isArray(choices.data) && !choices.errors.length ? choices.data : null;
  const advanced = Boolean(params.known_at || params.published_before || params.record_id || params.page || params.source_version);
  const suggested = ["local_tfidf_fallback_v1","local_phrase_equivalent_v1"].includes(result?.data?.ranking_method??"");
  const compare = result?.data?.results.some(hit => hit.passage_id === params.compare) ? params.compare : undefined;
  return <>
    <Panel title="Find source passages"><form method="get" action="/search" className="form-grid">
      <input type="hidden" name="mode" value="passages"/>
      <label>Passage search terms<input type="search" name="q" defaultValue={params.q} minLength={2} maxLength={200} required/></label>
      {companies ? <label>Company<select name="company_id" defaultValue={params.company_id ?? ""}>
        <option value="">All companies</option>
        {params.company_id && !companies.some(c => String(c.id) === params.company_id) &&
          <option value={params.company_id}>Unavailable company #{params.company_id}</option>}
        {companies.map(c=><option key={c.id} value={c.id}>{c.ticker} · {c.name} · {c.primary_exchange || c.market}</option>)}
      </select></label> : <label>Company ID<input type="number" min={1} step={1} name="company_id" defaultValue={params.company_id}/>
        <small>Company names unavailable. Keep the ID to preserve your search.</small></label>}
      <label>Source kind<select name="source_kind" defaultValue={params.source_kind ?? ""}><option value="">All eligible sources</option>
        <option value="document">Source documents</option><option value="brief_source">Private brief sources</option></select></label>
      <label>Source date from<input type="date" name="date_from" defaultValue={params.date_from}/></label>
      <label>Source date through<input type="date" name="date_to" defaultValue={params.date_to}/></label>
      <details className="passage-advanced" open={advanced}>
        <summary>Exact source, page and time filters</summary>
        <div className="form-grid">
      <CutoffInput label="Published by" name="published_before" value={params.published_before}/>
      <CutoffInput label="Evidence recorded by" name="known_at" value={params.known_at}/>
      <label>Source record ID<input type="number" min={1} step={1} name="record_id" defaultValue={params.record_id}/></label>
      <label>Original PDF page<input type="number" min={1} step={1} name="page" defaultValue={params.page}/></label>
      <label>Exact source version<input name="source_version" defaultValue={params.source_version}/></label>
        </div>
      </details>
      <label><input type="checkbox" name="related" value="true" defaultChecked={params.related === "true"}/>
        Suggest related passages when there are no matches</label>
      <button type="submit">Search passages</button>
    </form></Panel>
    {result && (!result.data || result.errors.length ? <p role="alert">{result.errors[0]?.message ?? "Passage search unavailable."}</p>
      : <section className="search-results" aria-label="Source passage results"><p>{result.data.results.length} {suggested ? "suggested passages" : "matching passages"} · {result.data.ranking_method}</p>
        {!result.data.results.length && <p>No matching evidence in this scope. Check the source dates and filters.</p>}
        {suggested && <p>Local phrase or text similarity only. Verify the full claim before using a suggestion as evidence.</p>}
        {result.data.ranking_method === "related_scope_too_large" && <p>Too many passages for suggestions. Narrow the company or date range.</p>}
        {params.compare && !compare && <p role="alert">Selected passage is no longer in these results.</p>}
        {result.data.results.map(row => <Passage key={row.passage_id} row={row} query={saved} compare={compare} selected={false}/>)}</section>)}
  </>;
}
