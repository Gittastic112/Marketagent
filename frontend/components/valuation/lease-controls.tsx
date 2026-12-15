import type { FirstCommand } from "@/lib/api/first-valuation";

export const initialLease = {basis: "draft", payments: "", rate: "", note: "", excluded: false, adjusted: false};
type LeaseForm = typeof initialLease;

export function leaseCommand(form: LeaseForm, currency: string | null, model: string): Partial<FirstCommand> {
  if (model === "financial_services" || form.basis === "draft") return {};
  if (!form.adjusted || !form.excluded) throw new Error("Confirm both operating and financing treatments first.");
  if (form.basis === "reported") return {lease_basis_confirmed: true};
  const rows = form.payments.trim().split(/[,\n]/).map(x=>x.trim());
  if (model !== "fcff_dcf" || !currency || rows.length > 60 || [...rows,form.rate].some(x=>!/^([0-9]+(\.[0-9]+)?|\.[0-9]+)$/.test(x) || !Number.isFinite(Number(x)))
      || form.note.trim().length < 10) throw new Error("Check each annual payment, the decimal rate, model currency and rationale.");
  return {lease_schedule: {payments: rows.map(Number), currency, discount_rate: Number(form.rate),
    rationale: form.note.trim(), excluded_from_debt: form.excluded, adjusted_operations: form.adjusted}};
}

export function LeaseControls({value:v,onChange,busy,currency,allowSchedule}: {
  value: LeaseForm; onChange: (v:LeaseForm)=>void; busy:boolean; currency:string|null; allowSchedule:boolean;
}) {
  return <details><summary>Operating lease treatment</summary>
    <fieldset disabled={busy} className="space-y-2">
      <label>Lease basis<select value={v.basis} onChange={e=>onChange({...initialLease,basis:e.target.value})}>
        <option value="draft">Keep the draft treatment</option>
        <option value="reported">Confirm a separately deducted liability</option>
        {allowSchedule && <option value="schedule">Discount a payment schedule</option>}
      </select></label>
      <p>The bridge deducts leases separately. Keep a zero separate deduction if already covered by debt or expensed in operating costs.
        The calculator does not adjust profit or reinvestment automatically.</p>
      {v.basis === "schedule" && <>
        <p>User Assumption · Enter the full schedule in {currency || "model currency"}, end of year one first. This replaces the draft deduction in this preview.</p>
        <label>Annual payments (comma separated)<textarea value={v.payments} onChange={e=>onChange({...v,payments:e.target.value})}/></label>
        <label>Borrowing rate (decimal)<input inputMode="decimal" value={v.rate} onChange={e=>onChange({...v,rate:e.target.value})}/></label>
        <label>Lease rationale<textarea value={v.note} maxLength={1500} onChange={e=>onChange({...v,note:e.target.value})}/></label>
      </>}
      {v.basis !== "draft" && <>
        <label><input type="checkbox" checked={v.excluded} onChange={e=>onChange({...v,excluded:e.target.checked})}/>Debt excludes these leases</label>
        <label><input type="checkbox" checked={v.adjusted} onChange={e=>onChange({...v,adjusted:e.target.checked})}/>Operating inputs reflect capitalization</label>
      </>}
    </fieldset>
  </details>;
}
