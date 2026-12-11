"use client";

import {useCallback,useState} from "react";
import Link from "next/link";
import type {RawDocument} from "@/lib/api/documents";
import {getDocumentAsset,listCompanyFilings} from "@/lib/api/model-sources";
import type {ValuationVersionReceipt} from "@/lib/api/valuation-preview";
import {useLatestResource} from "@/lib/use-latest-resource";

function PdfPages({document,initialPage=1}:{document:number;initialPage?:number}) {
  const asset = useLatestResource(useCallback(() => getDocumentAsset(document),[document]));
  const [page,setPage] = useState(String(initialPage));
  const [failedPage,setFailedPage] = useState("");
  if (asset.status === "error") return <p role="alert">Original PDF unavailable. <button type="button" onClick={() => void asset.reload().catch(() => {})}>Retry PDF</button></p>;
  if (!asset.data) return <p role="status">Loading PDF information…</p>;
  if (asset.data.mime_type !== "application/pdf" || asset.data.raw_document_id !== document) return <p>No retained PDF is available.</p>;
  const count = asset.data.page_count;
  const valid = /^\d+$/.test(page) && Number(page) >= 1 && Number(page) <= count;
  return <section aria-label="Retained original PDF">
    <label>Original PDF page<input type="number" min={1} max={count} step={1} value={page} onChange={e => setPage(e.target.value)}/></label>
    <p>{asset.data.original_filename} · {count} pages</p>
    {valid ? <>
      <a href={`/api/backend/api/raw-documents/${document}/asset/content#page=${Number(page)}`} target="_blank" rel="noreferrer">Open original PDF at page {Number(page)}</a>
      {failedPage === page ? <p role="alert">Page preview unavailable. <button type="button" onClick={() => setFailedPage("")}>Retry page</button></p>
        : <img key={page} loading="lazy" src={`/api/backend/api/raw-documents/${document}/asset/pages/${Number(page)}.png?scale=1`}
            alt={`Page ${Number(page)} of ${asset.data.original_filename}`} style={{maxWidth:"100%",height:"auto"}} onError={() => setFailedPage(page)}/>}
    </> : <p role="status">Choose a page from 1 to {count}.</p>}
  </section>;
}

function CompanyOriginals({companyId}:{companyId:number}) {
  const filings = useLatestResource(useCallback(() => listCompanyFilings(companyId),[companyId]));
  const [selected,setSelected] = useState("");
  const document = filings.data?.find(item => String(item.id) === selected);
  const title = (row:RawDocument) => row.title + (row.published_at ? " · " + row.published_at.slice(0,10) : " · Publication date unavailable");
  return <details><summary>Browse company filings</summary>
    <p>These are records in the company library. The saved model’s evidence is listed above.</p>
    {filings.status === "error" ? <p role="alert">Company filings unavailable. <button type="button" onClick={() => void filings.reload().catch(() => {})}>Retry filings</button></p>
      : !filings.data ? <p role="status">Loading filings…</p> : !filings.data.length ? <p>No company filings are available.</p>
      : <label>Company filing<select value={selected} onChange={e => setSelected(e.target.value)}><option value="">Select a filing</option>
        {filings.data.map(item => <option key={item.id} value={item.id}>{title(item)}</option>)}</select></label>}
    {document && <><Link href={`/documents/${document.id}/sections`}>Inspect filing sections</Link>
      {document.raw_payload_json?.source_kind === "pdf_filing_upload" && <PdfPages key={document.id} document={document.id}/>}</>}
  </details>;
}

export function ModelSourcePane({companyId,receipt}:{companyId:number;receipt?:ValuationVersionReceipt}) {
  const [choice,setChoice] = useState("");
  const bindings = receipt?.sources?.filter(item => item.source) ?? [];
  const selected = bindings.find(item => String(item.ref.id) === choice)?.source;
  const page = selected?.locator.page ?? selected?.locator.source_page;
  return <section aria-label="Saved model sources">
    <h3>Source evidence</h3>
    {bindings.length ? <label>Saved source revision<select value={choice} onChange={e => setChoice(e.target.value)}>
      <option value="">Select a source</option>{bindings.map(item => <option key={item.ref.target_field + item.ref.id} value={item.ref.id}>{item.ref.target_field.replaceAll("_"," ")} · revision {item.source!.revision_number}</option>)}
    </select></label> : <p>No source revisions are bound to this saved version.</p>}
    {selected && <><p>{selected.claim_type} · {selected.value} {selected.unit}</p><p>{selected.passage}</p>
      <Link href={`/documents/${selected.document_id}/sections?candidate_id=${selected.candidate_id}`}>Inspect saved source revision</Link>
      {typeof page === "number" && Number.isSafeInteger(page) && page > 0 && String(selected.locator.type).startsWith("pdf_")
        && <PdfPages key={selected.document_id + ":" + page} document={selected.document_id} initialPage={page}/>}</>}
    <CompanyOriginals companyId={companyId}/>
  </section>;
}
