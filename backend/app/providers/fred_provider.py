import logging
import math
import re
from datetime import date
from typing import Any

from app.providers.base import BaseMacroProvider
from app.providers.fixed_json import FixedJsonError, NoRedirect as _NoRedirect, fetch_json, read_json

logger = logging.getLogger(__name__)
MAX_RESPONSE_BYTES = 5_000_000


class FredRequestRejected(RuntimeError):
    """A provider-side bad-request response with no query string in the error."""


class FredTransportUnavailable(RuntimeError):
    """A temporary FRED unavailability with no query string or body in the error."""


def _read_json_response(response) -> dict[str, Any]:
    return read_json(response, max_bytes=MAX_RESPONSE_BYTES)


class FredProvider(BaseMacroProvider):
    """
    Provider for Federal Reserve Economic Data (FRED).
    Requires a FRED API key.
    """

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key
        self.base_url = "https://api.stlouisfed.org/fred"

    @property
    def provider_name(self) -> str:
        return "FRED"

    def _request(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        # FRED requires a query key. urllib avoids httpx's full-URL INFO logs;
        # a fixed TLS endpoint, no proxy and no redirect keep it at that endpoint.
        if self.base_url != "https://api.stlouisfed.org/fred":
            raise ValueError("Unsupported FRED endpoint.")
        try:
            return fetch_json(f"{self.base_url}/{endpoint}", params, max_bytes=MAX_RESPONSE_BYTES)
        except FixedJsonError as exc:
            if exc.status_code == 400:
                raise FredRequestRejected("FRED rejected the requested series or vintage window.") from None
            if exc.kind in {"unavailable", "timeout"} or exc.status_code == 429 or (exc.status_code or 0) >= 500:
                raise FredTransportUnavailable("FRED is temporarily unavailable.") from None
            raise RuntimeError("FRED request failed or exceeded processing limits.") from None
        except Exception:
            raise RuntimeError("FRED request failed or exceeded processing limits.") from None

    def fetch_series_info(self, series_id: str) -> dict[str, Any]:
        """Fetch metadata about a specific FRED series."""
        if not self.api_key:
            raise ValueError("FRED API key is required to fetch series data.")

        params = {
            "series_id": series_id,
            "api_key": self.api_key,
            "file_type": "json",
        }
        data = self._request("series", params)
        series = data.get("seriess")
        if not isinstance(series, list) or not series or not isinstance(series[0], dict):
            raise RuntimeError("FRED returned invalid or missing series metadata.")
        return series[0]

    def fetch_observations(
        self,
        series_id: str,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Fetch the latest observations for a given FRED series."""
        if not self.api_key:
            raise ValueError("FRED API key is required to fetch observations.")

        params = {
            "series_id": series_id,
            "api_key": self.api_key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": limit,
        }
        data = self._request("series/observations", params)
        observations = data.get("observations", [])
        if not isinstance(observations, list):
            raise RuntimeError("FRED returned invalid observation data.")
        return observations

    def fetch_vintage_observations(
        self, series_id: str, *, as_of: date, observation_start: date,
        observation_end: date, mode: str = "as_of", max_pages: int = 5, retained: dict | None = None,
    ) -> dict[str, Any]:
        """Retrieve ALFRED revisions, retaining intervals and an explicit cutoff.

        This does not mutate the application's current-value macro table. A
        bounded request may be partial; callers must preserve that status.
        """
        if not self.api_key and retained is None:
            raise ValueError("FRED API key is required to fetch observations.")
        series_id = series_id.strip().upper()
        if (not re.fullmatch(r"[A-Z0-9_.-]{1,80}", series_id)
                or observation_start > observation_end or as_of > date.today()
                or mode not in {"as_of", "initial_release"} or not 1 <= max_pages <= 10):
            raise ValueError("Invalid FRED vintage request.")
        raw_pages, revisions = [], []
        output_type = 4 if mode == "initial_release" else 1
        history_start = "1776-07-04"
        if retained and mode == "as_of" and retained["observations"] and retained["observations"][0].get("realtime_start") == as_of.isoformat():
            history_start = as_of.isoformat()
        seen_revisions: dict[tuple[date, date], tuple[float | None, date]] = {}
        count = None
        offset = 0
        interrupted = False
        for _ in range(max_pages):
            params = {
                "series_id": series_id, "api_key": self.api_key, "file_type": "json",
                "realtime_start": history_start, "realtime_end": as_of.isoformat(),
                "observation_start": observation_start.isoformat(),
                "observation_end": observation_end.isoformat(), "output_type": output_type,
                "units": "lin", "order_by": "observation_date", "sort_order": "asc", "limit": 1000,
                "offset": offset,
            }
            if retained is None:
                try:
                    data = self._request("series/observations", params)
                except FredTransportUnavailable:
                    if not raw_pages:
                        raise
                    interrupted = True
                    break
                except FredRequestRejected:
                    if offset or mode != "as_of" or history_start == as_of.isoformat():
                        raise
                    # Daily series can exceed FRED's limit on historical vintages.
                    # A one-day as-of snapshot can still answer the requested date.
                    history_start = params["realtime_start"] = as_of.isoformat()
                    data = self._request("series/observations", params)
            else:
                pages = retained["observations"]
                if len(raw_pages) >= len(pages):
                    raise ValueError("The retained vintage ends before the requested page budget.")
                data = pages[len(raw_pages)]
                if data.get("output_type") != output_type:
                    raise ValueError("The retained FRED output type differs from the requested selection.")
            echoed = ("series_id", "units", "realtime_start", "realtime_end", "observation_start",
                      "observation_end", "output_type", "order_by", "sort_order")
            if any(key in data and str(data[key]) != str(params[key]) for key in echoed):
                raise RuntimeError("FRED returned a different vintage request basis.")
            rows, reported_count = data.get("observations"), data.get("count")
            if (not isinstance(rows, list) or len(rows) > 1000
                    or isinstance(reported_count, bool) or not isinstance(reported_count, int)
                    or reported_count < 0 or len(rows) > max(0, reported_count - offset)
                    or data.get("offset", offset) != offset or (count is not None and count != reported_count)):
                raise RuntimeError("FRED returned inconsistent vintage pagination.")
            count = reported_count
            if not rows and offset < count:
                raise RuntimeError("FRED returned an incomplete vintage page.")
            raw_pages.append(data)
            for row in rows:
                try:
                    observed = date.fromisoformat(row["date"])
                    start = date.fromisoformat(row["realtime_start"])
                    end = date.fromisoformat(row["realtime_end"])
                    raw_value = row["value"]
                    value = None if raw_value == "." else float(raw_value)
                    if (isinstance(raw_value, bool) or (value is not None and not math.isfinite(value))
                            or start > end or not observation_start <= observed <= observation_end
                            or start > as_of):
                        raise ValueError
                except (KeyError, ValueError, TypeError, OverflowError):
                    raise RuntimeError("FRED returned invalid vintage observations.") from None
                identity, content = (observed, start), (value, end)
                if identity in seen_revisions and seen_revisions[identity] != content:
                    raise RuntimeError("FRED returned conflicting vintage observations.")
                seen_revisions[identity] = content
                revisions.append({"date": observed.isoformat(), "value": value,
                    "raw_value": raw_value, "realtime_start": start.isoformat(),
                    "realtime_end": end.isoformat()})
            offset += len(rows)
            if offset >= count:
                break
        last_end = {}
        for (observed, start), (_, end) in sorted(seen_revisions.items()):
            if observed in last_end:
                if mode == "initial_release" or start <= last_end[observed]:
                    raise RuntimeError("FRED returned conflicting vintage intervals.")
            last_end[observed] = end
        selected: dict[str, dict] = {}
        for row in revisions:
            if mode == "as_of" and row["realtime_end"] < as_of.isoformat():
                continue
            previous = selected.get(row["date"])
            if previous and row["realtime_start"] == previous["realtime_start"]:
                if row["value"] != previous["value"]:
                    raise RuntimeError("FRED returned conflicting vintage observations.")
                continue
            selected[row["date"]] = row
        pages_complete = offset >= (count or 0)
        warnings = [] if pages_complete else ["VINTAGE_PAGE_FETCH_INTERRUPTED" if interrupted else "VINTAGE_PAGE_BUDGET_EXHAUSTED"]
        point_only = history_start == as_of.isoformat()
        if point_only:
            warnings.append("AS_OF_ONLY_VINTAGE_START_IS_NOT_RELEASE_DATE")
        vintages = sorted({row["realtime_start"] for row in selected.values()}) if mode == "initial_release" else [as_of.isoformat()]
        metadata = {}
        bases = {}
        for day in vintages[:10]:
            request = {"series_id": series_id, "realtime_start": day, "realtime_end": day}
            if retained is None:
                try:
                    response = self._request("series", {**request, "file_type": "json", "api_key": self.api_key})
                except RuntimeError:
                    response = None
            else:
                item = retained["series"].get(day)
                response = item.get("response") if isinstance(item, dict) and item.get("request") == request else None
            metadata[day] = {"request": request, "response": response}
            series = response.get("seriess") if isinstance(response, dict) else None
            if isinstance(series, list) and len(series) == 1 and isinstance(series[0], dict):
                entry = series[0]
                if (entry.get("id") == series_id and entry.get("realtime_start") == day
                        and entry.get("realtime_end") == day and all(isinstance(entry.get(k), str) and entry[k].strip()
                            for k in ("units", "frequency", "seasonal_adjustment"))):
                    bases[day] = {k: entry[k] for k in ("units", "frequency", "seasonal_adjustment")}
        for observation in selected.values():
            day = observation["realtime_start"] if mode == "initial_release" else as_of.isoformat()
            observation["basis_vintage"] = day
            observation["series_basis"] = bases.get(day)
            observation["vintage_start_basis"] = "requested_as_of_day" if point_only else "provider_interval"
        if any(day not in bases for day in vintages):
            warnings.append("VINTAGE_SERIES_BASIS_UNAVAILABLE")
        complete = pages_complete and len(bases) == len(vintages)
        numeric = sum(row["value"] is not None for row in selected.values())
        missing = len(selected) - numeric
        if not selected:
            observation_status = "empty"
            warnings.append("NO_OBSERVATIONS_IN_RETURNED_VINTAGE")
        elif not numeric:
            observation_status = "missing"
            warnings.append("ALL_SELECTED_VINTAGE_VALUES_MISSING")
        else:
            observation_status = "partial_missing" if missing else "available"
            if missing:
                warnings.append("SOME_SELECTED_VINTAGE_VALUES_MISSING")
        return {"series_id": series_id, "as_of": as_of.isoformat(), "mode": mode,
            "observations": [selected[key] for key in sorted(selected)], "revisions": revisions,
            "observation_status": observation_status, "numeric_count": numeric, "missing_value_count": missing,
            "latest_observation_date": max(selected, default=None),
            "latest_vintage_start": None if point_only else max((row["realtime_start"] for row in selected.values()), default=None),
            "history_scope": "as_of_day_only" if point_only else "revision_intervals",
            "output_type": output_type, "pages_complete": pages_complete,
            "raw_pages": raw_pages, "complete": complete, "fetched_count": offset,
            "metadata_responses": metadata, "series_basis": bases, "transformation": "lin",
            "expected_count": count, "warnings": warnings}
