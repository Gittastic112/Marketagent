"use client";
import {useState} from "react";

type Observation = {
  date:string; value:number | null; raw_value:string; realtime_start:string; realtime_end:string;
  series_basis?: {units?:string} | null;
};

function isObservation(row: unknown): row is Observation {
  if (!row || typeof row !== "object") return false;
  const item = row as Record<string,unknown>;
  return typeof item.date === "string" && typeof item.realtime_start === "string" && typeof item.realtime_end === "string"
    && typeof item.raw_value === "string" && (item.value === null || typeof item.value === "number");
}

export function VintageObservations({data, pointOnly}: {data:unknown; pointOnly:boolean}) {
  const [page,setPage] = useState(0);
  if (!Array.isArray(data)) return null;
  const items = data.filter(isObservation);
  if (!items.length) return <p>No observations are available for this selection.</p>;
  const first = page * 25;
  return <details><summary>Selected observations ({items.length})</summary>
    <div className="table-wrap" role="region" aria-label="Selected economic observations" tabIndex={0}>
      <table><thead><tr><th>Observation date</th><th>Reported value</th><th>Units</th><th>Revision available from</th><th>Revision through</th></tr></thead>
        <tbody>{items.slice(first,first+25).map(row => <tr key={row.date}>
          <th scope="row">{row.date}</th><td>{row.value === null ? "Missing" : row.raw_value}</td>
          <td>{typeof row.series_basis?.units === "string" ? row.series_basis.units : "Unavailable"}</td>
          <td>{pointOnly ? "Release date unavailable" : row.realtime_start}</td><td>{pointOnly ? "Unavailable" : row.realtime_end === "9999-12-31" ? "Open-ended" : row.realtime_end}</td>
        </tr>)}</tbody></table>
    </div>
    {items.length > 25 && <div className="button-row">
      <button type="button" disabled={!page} onClick={() => setPage(p => p-1)}>Previous observations</button>
      <span>{first+1} through {Math.min(first+25, items.length)} of {items.length}</span>
      <button type="button" disabled={first+25 >= items.length} onClick={() => setPage(p => p+1)}>Next observations</button>
    </div>}
  </details>;
}
