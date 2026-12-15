import {SourceDrawer} from "@/components/research/source-drawer";
import {PricePinDecision} from "@/components/price-pin-decision";
import {ResearchOriginLink} from "@/components/chart-return-links";
import {pinSourceLink, priceChartRange, researchReturn, withResearchReturn} from "@/lib/research-return";
import { RetainedActionForm } from "@/components/retained-action-form";
import Link from "next/link";
import { createThesisAssumption, createThesisChange, deleteThesisAssumption, updateThesisAssumption } from "@/app/actions";
import { DeleteRecordForm } from "@/components/delete-record-form";
import { SelectField, TextAreaField, TextField } from "@/components/form-fields";
import { EmptyState, ErrorState, PageHeader, Panel } from "@/components/page";
import { DataStateNotices } from "@/components/ui/data-states";
import { serverFetchApiResponse } from "@/lib/server-api";
import type { Company, ThesisNote } from "@/lib/api";
import type { PricePin } from "@/lib/api/price-timeline";
import { hasUsableData } from "@/lib/data-state-meta";
import { formatDataLabel } from "@/lib/formatting";

async function createAssumptionAction(formData: FormData) {
  "use server";
  const thesisNoteId = formData.get("thesis_note_id") as string;
  await createThesisAssumption(formData, thesisNoteId);
}

async function updateAssumptionAction(formData: FormData) {
  "use server";
  const thesisNoteId = formData.get("thesis_note_id") as string;
  await updateThesisAssumption(formData, thesisNoteId);
}

async function deleteAssumptionAction(formData: FormData) {
  "use server";
  const thesisNoteId = formData.get("thesis_note_id") as string;
  await deleteThesisAssumption(formData, thesisNoteId);
}

async function createChangeAction(formData: FormData) {
  "use server";
  const thesisNoteId = formData.get("thesis_note_id") as string;
  await createThesisChange(formData, thesisNoteId);
}

const CONFIDENCE_LEVELS = ["low", "medium", "high"] as const;

function confidenceOptions() {
  return CONFIDENCE_LEVELS.map((level) => (
    <option key={level} value={level}>
      {level}
    </option>
  ));
}

function confidenceBadgeClass(level: string): string {
  if (level === "high") return "badge";
  if (level === "low") return "badge badge-warn";
  return "badge";
}

type ThesisNoteDetailProps = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{return_to?: string | string[]; price_range?: string | string[]}>;
};

export default async function ThesisNoteDetailPage({ params, searchParams }: ThesisNoteDetailProps) {
  try {
    const { id } = await params;
    const query = await searchParams;
    const origin = researchReturn(query.return_to);
    const range = priceChartRange(query.price_range);
    const noteId = Number(id);
    const [noteRes, companiesRes, pricePins] = await Promise.all([
      serverFetchApiResponse<ThesisNote>(`/thesis-notes/${noteId}`),
      serverFetchApiResponse<Company[]>("/companies"),
      serverFetchApiResponse<PricePin[]>(`/thesis-notes/${noteId}/price-pins`)
    ]);
    const note = noteRes.data!;
    const companies = companiesRes.data || [];

    const company = companies.find((c) => c.id === note.company_id);
    const companyTicker = company?.ticker ?? `Company #${note.company_id}`;

    return (
      <>
        <ResearchOriginLink origin={origin} />
        <PageHeader
          eyebrow={companyTicker}
          title={note.title}
          status={`Status: ${note.status} · Drift: ${note.thesis_drift_score.toFixed(2)}`}
        />
        <DataStateNotices
          metas={[noteRes.meta, companiesRes.meta]}
          partialMessage="Company linkages failed to load. The company name may not display correctly."
          mockMessage="This thesis detail view includes mock data. Treat affected assumptions as placeholders."
        />

        <div style={{ marginBottom: "12px" }}>
          <Link href="/thesis-notes" style={{ color: "var(--accent)", fontSize: "14px" }}>
            ← Back to Thesis Notes
          </Link>
        </div>

        {/* Thesis text */}
        <Panel title="Thesis">
          <div className="brief-list">
            <div className="brief-item">
              <p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{note.thesis_text}</p>
            </div>
          </div>
        </Panel>

        <section id="price-pins" aria-label="Pinned price notes"><Panel title="Pinned price notes">
          {!hasUsableData(pricePins) ? <ErrorState message="Pinned notes could not be loaded." errors={pricePins.errors} />
            : pricePins.data.length ? <ul className="price-detail-list">{pricePins.data.map(pin => <li key={pin.id} id={`price-pin-${pin.id}`}>
              <Link href={withResearchReturn(`/companies/${pin.company_id}?price_series=${pin.anchor.key}&price_date=${pin.anchor.date}&thesis=${note.id}&pin=${pin.id}#price-history`,origin,range)}>
                {pin.anchor.symbol} · {pin.anchor.date} · {pin.anchor.currency} {pin.anchor.price}
              </Link>
              <small>{pin.anchor.claim_type === "Mock Data" ? "Mock Data · " : ""}Close when pinned · {formatDataLabel(pin.anchor.provider)} · {formatDataLabel(pin.anchor.adjustment)}</small>
              <p className="price-note-text">{pin.text}</p>
              <PricePinDecision pin={pin} origin={origin} range={range} />
            </li>)}</ul> : <p>Open a date on the <Link href={`/companies/${note.company_id}#price-history`}>company price chart</Link> to pin a note to this thesis.</p>}
        </Panel></section>

        {/* Assumptions */}
        <Panel title="Assumptions">
          <RetainedActionForm label="Create assumption" resetOnSuccess action={createAssumptionAction} className="form-grid">
            <input name="thesis_note_id" type="hidden" value={note.id} />
            <TextAreaField className="field field-wide" id="new-assumption-desc" label="Description" name="description" required rows={2} />
            <TextField id="new-assumption-category" label="Category" name="category" maxLength={100} />
            <SelectField defaultValue="medium" id="new-assumption-importance" label="Importance" name="importance">
              {confidenceOptions()}
            </SelectField>
            <TextAreaField className="field field-wide" id="new-assumption-falsification" label="What would disprove this?" name="falsification_trigger" maxLength={20000} rows={2} />
            <SelectField defaultValue="medium" id="new-assumption-orig" label="Original Confidence" name="original_confidence">
              {confidenceOptions()}
            </SelectField>
            <SelectField defaultValue="medium" id="new-assumption-curr" label="Current Confidence" name="current_confidence">
              {confidenceOptions()}
            </SelectField>
            <div className="button-row">
              <button type="submit">Add Assumption</button>
            </div>
          </RetainedActionForm>
          {note.assumptions.length === 0 ? (
            <EmptyState label="No assumptions recorded yet." />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Description</th>
                    <th>Original</th>
                    <th>Current</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {note.assumptions.map((a) => (
                    <tr key={a.id}>
                      <td>
                        {a.description}
                        <p className="muted">{a.category || "General"} · Importance: {a.importance || "Not recorded"}</p>
                        <p style={{ whiteSpace: "pre-wrap" }}>What would disprove this: {a.falsification_trigger || "Not recorded"}</p>
                      </td>
                      <td>
                        <span className={confidenceBadgeClass(a.original_confidence)}>{a.original_confidence}</span>
                      </td>
                      <td>
                        <span className={confidenceBadgeClass(a.current_confidence)}>{a.current_confidence}</span>
                      </td>
                      <td>
                        <div className="action-stack">
                          <details className="edit-panel">
                            <summary>Edit</summary>
                            <RetainedActionForm label="Update assumption" action={updateAssumptionAction} className="inline-form">
                              <input name="id" type="hidden" value={a.id} />
                              <input name="thesis_note_id" type="hidden" value={note.id} />
                              <TextAreaField className="field field-full" defaultValue={a.description} id={`edit-desc-${a.id}`} label="Description" name="description" required rows={2} />
                              <TextField defaultValue={a.category ?? ""} id={`edit-category-${a.id}`} label="Category" name="category" maxLength={100} />
                              <SelectField defaultValue={a.importance ?? ""} id={`edit-importance-${a.id}`} label="Importance" name="importance">
                                <option value="">Not recorded</option>
                                {confidenceOptions()}
                              </SelectField>
                              <TextAreaField className="field field-full" defaultValue={a.falsification_trigger ?? ""} id={`edit-falsification-${a.id}`} label="What would disprove this?" name="falsification_trigger" maxLength={20000} rows={2} />
                              <SelectField defaultValue={a.original_confidence} id={`edit-orig-${a.id}`} label="Original Confidence" name="original_confidence">
                                {confidenceOptions()}
                              </SelectField>
                              <SelectField defaultValue={a.current_confidence} id={`edit-curr-${a.id}`} label="Current Confidence" name="current_confidence">
                                {confidenceOptions()}
                              </SelectField>
                              <div className="button-row">
                                <button className="secondary-button" type="submit">Save</button>
                              </div>
                            </RetainedActionForm>
                          </details>
                          <RetainedActionForm label="Delete assumption" action={deleteAssumptionAction}>
                            <input name="id" type="hidden" value={a.id} />
                            <input name="thesis_note_id" type="hidden" value={note.id} />
                            <button className="danger-button" type="submit">Delete</button>
                          </RetainedActionForm>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        {/* Changes / Drift Log */}
        <Panel title="Change Log (Thesis Drift)">
          <RetainedActionForm label="Create change" resetOnSuccess action={createChangeAction} className="form-grid">
            <input name="thesis_note_id" type="hidden" value={note.id} />
            <TextAreaField className="field field-wide" id="new-change-summary" label="Change Summary" name="change_summary" required rows={2} />
            <TextField id="new-change-drift" label="Drift Score" name="drift_score" placeholder="0.0" type="number" step="any" />
            <div className="button-row">
              <button type="submit">Log Change</button>
            </div>
          </RetainedActionForm>
          {note.changes.length === 0 ? (
            <EmptyState label="No changes logged yet." />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Change Summary</th>
                    <th>Drift</th>
                    <th>Date</th>
                  </tr>
                </thead>
                <tbody>
                  {note.changes.map((c) => (
                    <tr key={c.id}>
                      <td>{c.change_summary}{c.price_review?.original && <SourceDrawer company={note.company_id} source={"document."+c.price_review.original.id}/>}{c.price_review && <p>{c.price_review.anchor?.date} · {c.price_review.anchor?.currency} {c.price_review.anchor?.price} · {c.price_review.original ? <Link href={c.price_review.anchor
                        ? pinSourceLink(c.price_review.original.id,note.id,c.price_review.pin_id,c.price_review.anchor,origin,range)
                        : withResearchReturn(`/documents/${c.price_review.original.id}/sections`,origin)}>{c.price_review.original.title}</Link> : "No matched original reviewed"}{c.price_review.valuation_version && <> · <Link href={`/companies/${note.company_id}/valuation/${c.price_review.valuation_version.model_id}?version=${c.price_review.valuation_version.id}`}>Open linked valuation version</Link></>}</p>}</td>
                      <td>{c.drift_score.toFixed(2)}</td>
                      <td>{new Date(c.created_at).toLocaleDateString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      </>
    );
  } catch {
    return (
      <>
        <PageHeader eyebrow="Research memory" title="Thesis Note" />
        <ErrorState message="Could not load this thesis note." />
      </>
    );
  }
}
