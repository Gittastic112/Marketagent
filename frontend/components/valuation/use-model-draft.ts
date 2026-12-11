"use client";

import {useCallback, useEffect, useRef, useState} from "react";
import {useSession} from "next-auth/react";
import type {ScenarioEntry} from "./first-model-scenario";

type ModelDraft = {
  fields: Record<string,string>;
  scenario?: {entries:ScenarioEntry[]; date:string};
};
type Field = HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;
function validScenario(value:unknown): value is NonNullable<ModelDraft["scenario"]> {
  if (!value || typeof value !== "object" || !("date" in value) || typeof value.date !== "string"
    || !("entries" in value) || !Array.isArray(value.entries) || value.entries.length > 40) return false;
  return value.entries.every(row => row && typeof row === "object" &&
    ["target_field","period_end","value","unit","basis","provenance","evidence_date"].every(key => typeof row[key] === "string"));
}
function editable(value:unknown): value is Field {
  return (value instanceof HTMLInputElement || value instanceof HTMLTextAreaElement || value instanceof HTMLSelectElement)
    && Boolean(value.name) && !value.disabled && !["hidden","password","file","button","submit"].includes(value.type);
}

export function useModelDraft(model:number, version:string, readOnly:boolean, restore:(draft:ModelDraft)=>void) {
  const {data:session} = useSession();
  const owner = (session?.user as {id?:string} | undefined)?.id;
  const key = owner && !readOnly ? JSON.stringify(["marketagent-model-draft",owner,model,version]) : null;
  const form = useRef<HTMLFormElement>(null);
  const values = useRef<ModelDraft>({fields:{}});
  const restoreLatest = useRef(restore);
  const [notice,setNotice] = useState("");
  const [loadedKey,setLoadedKey] = useState<string | null>(null);
  useEffect(() => {restoreLatest.current = restore;},[restore]);
  useEffect(() => {
    values.current = {fields:{}};
    setNotice("");
    if (!key || !form.current) return;
    try {
      const raw = sessionStorage.getItem(key);
      if (!raw) return;
      const draft = JSON.parse(raw) as ModelDraft;
      if (!draft.fields || typeof draft.fields !== "object" || Array.isArray(draft.fields) ||
          Object.values(draft.fields).some(value => typeof value !== "string") ||
          (draft.scenario !== undefined && !validScenario(draft.scenario))) throw new Error();
      for (const [name,value] of Object.entries(draft.fields)) {
        const input = form.current.elements.namedItem(name);
        if (editable(input) && typeof value === "string") input.value = value;
      }
      restoreLatest.current(draft);
      values.current = draft;
      setNotice("Restored unsaved changes for this version from this tab.");
    } catch {setNotice("This tab could not recover the unsaved changes.");}
    finally {setLoadedKey(key);}
  },[key]);
  const write = useCallback(() => {
    if (!key) return;
    try {
      sessionStorage.setItem(key,JSON.stringify(values.current));
      setNotice("Unsaved changes retained in this tab.");
    } catch {setNotice("This tab cannot retain these edits after navigation.");}
  },[key]);
  function record(field:unknown) {
    if (editable(field)) {values.current.fields[field.name]=field.value; write();}
  }
  function scenario(entries:ScenarioEntry[], date:string) {
    values.current.scenario = {entries,date};
    write();
  }
  function clear() {
    if (!key) return;
    try {sessionStorage.removeItem(key);} catch {setNotice("This tab could not clear its recovery copy."); return;}
    values.current = {fields:{}};
    setNotice("");
  }
  return {form, record, scenario, clear, notice, ready:Boolean(key && loadedKey === key)};
}
