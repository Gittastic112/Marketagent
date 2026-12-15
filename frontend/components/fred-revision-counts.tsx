import type { FredRevisionReview } from "@/lib/api/operations";

export function FredRevisionCounts({review}: {review: FredRevisionReview}) {
  return <small>
    {review.series_id} revisions · {review.reviewed_count} reviewed · {review.pending_count} pending
    {!!review.unavailable && <> · {review.unavailable} lack verifiable row details. Recheck the original dated receipt.</>}
    {review.reviewed_count > 0 && review.vintage_date && <> · <a href={`https://alfred.stlouisfed.org/series?seid=${encodeURIComponent(review.series_id)}`}>
      ALFRED vintage {review.vintage_date}
    </a></>}
  </small>;
}
