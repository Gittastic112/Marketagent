import Link from "next/link";
import {Panel} from "@/components/page";
import {serverFetchApiResponse} from "@/lib/server-api";
import {sourceLink} from "@/lib/source-link";
import type {EvidencePassage,PassageSearch} from "@/lib/api/evidence-passages";

export type PassageParams = {mode?:string; q?:string; company_id?:string; date_from?:string; date_to?:string;
  known_at?:string; published_before?:string; source_kind?:string; record_id?:string; source_version?:string; passage?:string; page?:string};
export const passageFilters = ["company_id","date_from","date_to","known_at","published_before","source_kind","record_id","source_version","page"] as const;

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
function Passage({row,selected,query}:{row:EvidencePassage;selected:boolean;query:URLSearchParams}) {
  const params = new URLSearchParams(query);
  params.set("passage",row.passage_id);
  const href = recordHref(row.source_href);
  const original = sourceLink(row.source_url);
  return <article className="panel search-result">
    <h3>{selected ? row.title : <Link href={"/search?" + params.toString()}>{row.title}</Link>}</h3>
    <p>{row.source_kind.replaceAll("_"," ")} #{row.record_id} · {row.scope} · Source date {row.source_date ?? "unavailable"}</p>
    <blockquote>{row.quote}</blockquote><p>Characters {row.start_char} to {row.end_char}{row.page != null && <> · Page {row.page}</>}</p>
    {selected && <><p>Published {row.published_at ?? "at an unavailable time"} · Recorded {row.observed_at}</p><p>Source version · <code>{row.source_version}</code></p>
      <p>Text SHA-256 · <code>{row.text_sha256}</code></p>
      {row.text_basis === "html_visible_text_v1" && <details><summary>Original HTML location</summary><p>Characters {row.original_start_char} to {row.original_end_char}</p><p>Original span SHA-256 · <code>{row.original_span_sha256}</code></p></details>}
      {href && <Link href={href}>Open source record</Link>} {original && <a href={original} target="_blank" rel="noreferrer">Open published original</a>}</>}
  </article>;
}

export async function SourcePassageSearch({params}:{params:PassageParams}) {
  const saved = queryFor(params);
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
  const result = params.q && params.q.trim().length >= 2 ? await serverFetchApiResponse<PassageSearch>("/search/evidence/passages?" + request.toString()) : null;
  return <>
    <Panel title="Find source passages"><form method="get" action="/search" className="form-grid">
      <input type="hidden" name="mode" value="passages"/>
      <label>Passage search terms<input type="search" name="q" defaultValue={params.q} minLength={2} maxLength={200} required/></label>
      <label>Company ID<input type="number" min={1} step={1} name="company_id" defaultValue={params.company_id}/></label>
      <label>Source kind<select name="source_kind" defaultValue={params.source_kind ?? ""}><option value="">All eligible sources</option>
        <option value="document">Source documents</option><option value="brief_source">Private brief sources</option></select></label>
      <label>Source date from<input type="date" name="date_from" defaultValue={params.date_from}/></label>
      <label>Source date through<input type="date" name="date_to" defaultValue={params.date_to}/></label>
      <CutoffInput label="Published by" name="published_before" value={params.published_before}/>
      <CutoffInput label="Evidence recorded by" name="known_at" value={params.known_at}/>
      <label>Source record ID<input type="number" min={1} step={1} name="record_id" defaultValue={params.record_id}/></label>
      <label>Original PDF page<input type="number" min={1} step={1} name="page" defaultValue={params.page}/></label>
      <label>Exact source version<input name="source_version" defaultValue={params.source_version}/></label>
      <button type="submit">Search passages</button>
    </form></Panel>
    {result && (!result.data || result.errors.length ? <p role="alert">{result.errors[0]?.message ?? "Passage search unavailable."}</p>
      : <section className="search-results" aria-label="Source passage results"><p>{result.data.results.length} matching passages · {result.data.ranking_method}</p>
        {result.data.results.map(row => <Passage key={row.passage_id} row={row} query={saved} selected={false}/>)}</section>)}
  </>;
}
