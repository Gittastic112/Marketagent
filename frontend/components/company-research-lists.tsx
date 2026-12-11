"use client";

import Link from "next/link";
import { useSession } from "next-auth/react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Panel } from "@/components/page";
import type { Company } from "@/lib/api/companies";
import { archiveResearchList, readResearchList, researchLists, saveResearchList, type ResearchList } from "@/lib/api/research-lists";
import { moveMember, readListDraft, type ListDraft } from "@/lib/research-list-draft";
import { useLatestResource } from "@/lib/use-latest-resource";

type CompanyOption = Pick<Company, "id" | "name" | "ticker" | "market">;

function asDraft(list: ResearchList): ListDraft {
  return {id: list.id, version: list.version, name: list.name, companyIds: list.members.map(member => member.company_id)};
}

function ListEditor({owner, companies}: {owner: string; companies: CompanyOption[]}) {
  const [archived, setArchived] = useState(false);
  const [offset, setOffset] = useState(0);
  const loader = useCallback(() => researchLists(archived, offset), [archived, offset]);
  const page = useLatestResource(loader);
  const [draft, setDraft] = useState<ListDraft | null>(null);
  const [saved, setSaved] = useState<ResearchList | null>(null);
  const [dirty, setDirty] = useState(false);
  const [choice, setChoice] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const active = useRef(true);
  const key = JSON.stringify(["company-research-list-draft", owner]);

  useEffect(() => {
    active.current = true;
    try {
      const raw = sessionStorage.getItem(key);
      if (raw) {
        setDraft(readListDraft(raw));
        setDirty(true);
        setNotice("Recovered unsaved edits from this tab.");
      }
    } catch { setError("This tab could not recover its saved draft."); }
    return () => { active.current = false; };
  }, [key]);

  function open(list: ResearchList | null) {
    setDraft(list ? asDraft(list) : {id: null, version: 0, name: "", companyIds: []});
    setSaved(list); setDirty(false); setChoice(""); setError(""); setNotice("");
  }

  function edit(next: ListDraft) {
    setDraft(next); setDirty(true); setNotice(""); setError("");
    try { sessionStorage.setItem(key, JSON.stringify(next)); }
    catch { setError("This tab cannot retain your unsaved edits after navigation."); }
  }

  function clearStorage() {
    try { sessionStorage.removeItem(key); }
    catch { setError("This browser could not clear the previous tab draft."); }
  }

  async function perform(operation: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true; setBusy(true); setError(""); setNotice("");
    try { await operation(); }
    catch (cause) {
      if (active.current) setError(cause instanceof Error ? cause.message : "The request failed. Check the saved list before retrying.");
    } finally {
      lock.current = false;
      if (active.current) setBusy(false);
    }
  }

  async function save() {
    if (!draft) return;
    await perform(async () => {
      const list = await saveResearchList(draft);
      if (!active.current) return;
      clearStorage(); open(list); setNotice("List saved.");
      await page.reload();
    });
  }

  async function discard() {
    if (!draft) return;
    await perform(async () => {
      const latest = draft.id === null ? null : await readResearchList(draft.id);
      if (!active.current) return;
      open(latest); clearStorage(); setNotice("Unsaved changes discarded.");
    });
  }

  async function changeArchive() {
    if (!saved) return;
    await perform(async () => {
      const changed = await archiveResearchList(saved, !saved.archived);
      if (!active.current) return;
      setDraft(null); setSaved(null); setDirty(false); clearStorage();
      setNotice(changed.archived ? "List archived." : "List restored.");
      if (offset > 0 && page.data?.items.length === 1) setOffset(offset - page.data.limit);
      else await page.reload();
    });
  }

  const canSwitch = !dirty && !busy;
  const companyMap = new Map(companies.map(company => [company.id, company]));
  for (const member of saved?.members ?? []) {
    if (!companyMap.has(member.company_id)) companyMap.set(member.company_id, {...member, id: member.company_id});
  }
  const locked = Boolean(saved?.archived);
  return <>
    <div className="button-row">
      <label className="field" htmlFor="research-list-state">Show lists
        <select id="research-list-state" value={archived ? "archived" : "active"} disabled={!canSwitch}
          onChange={event => {setArchived(event.target.value === "archived"); setOffset(0); setDraft(null); setSaved(null); setError(""); setNotice("");}}>
          <option value="active">Active</option><option value="archived">Archived</option>
        </select>
      </label>
      <button type="button" className="secondary-button" disabled={!canSwitch} onClick={() => open(null)}>New research list</button>
    </div>
    {page.status === "loading" && <p role="status">Loading lists…</p>}
    {page.status === "error" && <div role="alert">{page.error} <button type="button" onClick={() => void page.reload().catch(() => {})}>Retry lists</button></div>}
    {page.data && <>
      {page.data.items.length ? <ul>{page.data.items.map(list => <li key={list.id}>
        <button type="button" className="secondary-button" disabled={!canSwitch} onClick={() => open(list)}>{list.name}</button>
        <span className="muted"> {list.members.length} {list.members.length === 1 ? "company" : "companies"}</span>
      </li>)}</ul> : <p>No {archived ? "archived" : "active"} lists.</p>}
      {page.data.total > page.data.limit && <div className="button-row">
        <button type="button" disabled={!canSwitch || offset === 0} onClick={() => setOffset(offset - page.data!.limit)}>Previous lists</button>
        <span>{offset + 1}–{Math.min(offset + page.data.limit, page.data.total)} of {page.data.total}</span>
        <button type="button" disabled={!canSwitch || offset + page.data.limit >= page.data.total} onClick={() => setOffset(offset + page.data!.limit)}>Next lists</button>
      </div>}
    </>}
    {draft && <div className="section-block">
      <label className="field" htmlFor="research-list-name">List name
        <input id="research-list-name" maxLength={100} value={draft.name} disabled={busy || locked}
          onChange={event => edit({...draft, name: event.target.value})} /></label>
      {draft.companyIds.length ? <ol aria-label="Ordered list members">{draft.companyIds.map((id, index) => {
        const company = companyMap.get(id);
        const label = company ? company.ticker + " · " + company.name + (company.market ? " (" + company.market + ")" : "") : "Unavailable company #" + id;
        return <li key={id}>
          {company ? <Link prefetch={false} href={"/companies/" + id}>{label}</Link> : <span>{label}</span>}
          {!locked && <div className="button-row">
            <button className="secondary-button" type="button" aria-label={"Move " + label + " up"} disabled={busy || index === 0} onClick={() => edit({...draft, companyIds: moveMember(draft.companyIds, index, -1)})}>Move up</button>
            <button className="secondary-button" type="button" aria-label={"Move " + label + " down"} disabled={busy || index === draft.companyIds.length - 1} onClick={() => edit({...draft, companyIds: moveMember(draft.companyIds, index, 1)})}>Move down</button>
            <button className="secondary-button" type="button" aria-label={"Remove " + label} disabled={busy} onClick={() => edit({...draft, companyIds: draft.companyIds.filter(member => member !== id)})}>Remove</button>
          </div>}
        </li>;
      })}</ol> : <p>No companies in this list.</p>}
      {!locked && <div className="button-row">
        <label className="field" htmlFor="research-list-company">Add a company
          <select id="research-list-company" value={choice} disabled={busy || draft.companyIds.length >= 500} onChange={event => setChoice(event.target.value)}>
            <option value="">Choose a company</option>
            {companies.filter(company => !draft.companyIds.includes(company.id)).map(company =>
              <option key={company.id} value={company.id}>{company.ticker} · {company.name} ({company.market})</option>)}
          </select></label>
        <button className="secondary-button" type="button" disabled={busy || !choice} onClick={() => {
          edit({...draft, companyIds: [...draft.companyIds, Number(choice)]}); setChoice("");
        }}>Add to list</button>
      </div>}
      <div className="button-row">
        {!locked && <button className="primary-button" type="button" disabled={busy || !dirty || !draft.name.trim()} onClick={() => void save()}>Save list</button>}
        {dirty && <button className="secondary-button" type="button" disabled={busy} onClick={() => void discard()}>Discard edits and reload</button>}
        {saved && !dirty && <button className="secondary-button" type="button" disabled={busy} onClick={() => void changeArchive()}>{locked ? "Restore list" : "Archive list"}</button>}
      </div>
      {dirty && <small>Unsaved changes in this tab.</small>}
    </div>}
    {busy && <p role="status">Waiting for the saved list…</p>}
    {notice && <p role="status">{notice}</p>}{error && <p role="alert">{error}</p>}
  </>;
}

export function CompanyResearchLists({companies}: {companies: CompanyOption[]}) {
  const {data: session, status} = useSession();
  const owner = (session?.user as {id?: string} | undefined)?.id;
  return <Panel title="Research lists">
    {owner ? <ListEditor key={owner} owner={owner} companies={companies} /> : <p role="status">
      {status === "loading" ? "Loading your session…" : "Sign in to open your lists."}
    </p>}
  </Panel>;
}
