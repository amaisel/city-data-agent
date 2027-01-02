"""Recompute borough noise complaint totals after excluding two address groups."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any

from nyc_data_agent.datasets import SERVICE_REQUESTS
from nyc_data_agent.db import Database, QueryResult

DEFAULT_YEAR = 2025
MIN_YEAR = 2000
MAX_YEAR = 9998
SOURCE = SERVICE_REQUESTS.sources[0].page_url
METHOD = (
    "Counts NYC 311 requests whose complaint type starts with Noise, for the five boroughs. "
    "Addresses are grouped by borough, ignoring case and outer spaces. "
    "Requests with missing addresses stay in the totals. "
    "Complaint counts measure reports to 311."
)

COVERAGE_SQL = """
SELECT min(created_date)::DATE AS first_date, max(created_date)::DATE AS last_date,
       count(*) FILTER (WHERE created_date >= DATE '{start}' AND created_date < DATE '{end}') AS year_requests
FROM service_requests
"""

RANKING_SQL = """
WITH by_address AS (
    SELECT borough, nullif(upper(trim(incident_address)), '') AS address, count(*) AS complaints
    FROM service_requests
    WHERE created_date >= DATE '{start}' AND created_date < DATE '{end}'
      AND complaint_type ILIKE 'noise%'
      AND borough IN ('BRONX', 'BROOKLYN', 'MANHATTAN', 'QUEENS', 'STATEN ISLAND')
    GROUP BY borough, address
), baseline AS (
    SELECT borough, sum(complaints)::BIGINT AS reported
    FROM by_address
    GROUP BY borough
), leader AS (
    SELECT borough FROM baseline ORDER BY reported DESC, borough LIMIT 1
), excluded AS (
    SELECT a.borough, a.address, a.complaints
    FROM by_address a JOIN leader USING (borough)
    WHERE a.address IS NOT NULL
    ORDER BY a.complaints DESC, a.address
    LIMIT 2
), totals AS (
    SELECT a.borough, b.reported,
           sum(CASE WHEN e.address IS NULL THEN a.complaints ELSE 0 END)::BIGINT AS adjusted,
           list(struct_pack(address := e.address, complaints := e.complaints)
                ORDER BY e.complaints DESC, e.address)
               FILTER (WHERE e.address IS NOT NULL) AS excluded_addresses
    FROM by_address a
    JOIN baseline b USING (borough)
    LEFT JOIN excluded e ON a.borough = e.borough AND a.address = e.address
    GROUP BY a.borough, b.reported
)
SELECT borough, reported, adjusted, excluded_addresses,
       rank() OVER (ORDER BY reported DESC) AS reported_rank,
       CASE WHEN max(adjusted) OVER () > 0 THEN rank() OVER (ORDER BY adjusted DESC) END AS adjusted_rank
FROM totals
ORDER BY reported_rank, borough
"""


@dataclass(frozen=True)
class NoiseInvestigation:
    year: int
    ranking: QueryResult
    coverage: QueryResult
    loaded_at: str | None

    @property
    def date_note(self) -> str:
        first, last, _ = self.coverage.rows[0]
        if first is None:
            return "The 311 table contains no dated requests."
        note = f"Observed 311 dates in this load are {first} through {last}."
        if first > dt.date(self.year, 1, 1) or last < dt.date(self.year, 12, 31):
            note += f" The observed range does not span all of {self.year}."
        return note

    @property
    def summary(self) -> str:
        if not self.ranking.rows:
            if self.coverage.rows[0][2] == 0:
                return f"This load contains no 311 requests for {self.year}."
            return f"No noise complaints with a recognized borough were found for {self.year}."
        borough, reported, _, sites, _, _ = self.ranking.rows[0]
        baseline_leaders = _leaders(self.ranking.rows, 1)
        name = "the Bronx" if borough == "BRONX" else borough.title()
        tie = f" {baseline_leaders} tied for first. The check used {name}." if " / " in baseline_leaders else ""
        if not sites:
            subject = name[:1].upper() + name[1:]
            lead = f"{baseline_leaders} tied for first. The check used {name}." if tie else f"{baseline_leaders} led."
            return f"{lead} {subject} had no recorded addresses to exclude."
        removed = sum(site["complaints"] for site in sites)
        addresses = "One address accounted" if len(sites) == 1 else "Two addresses accounted"
        result = f"{addresses} for {removed:,} of {name}'s {reported:,} reports ({removed / reported:.1%})."
        after = _leaders(self.ranking.rows, 2)
        if not after:
            change = "Zero reports remained after the exclusion."
        elif after == baseline_leaders:
            change = f"{after} still led after the exclusion."
        elif " / " in after:
            change = f"{after} tied for first after the exclusion."
        else:
            change = f"{after} led after the exclusion."
        return f"{result}{tie} {change}"

    def as_dict(self) -> dict[str, Any]:
        return {
            "year": self.year,
            "summary": self.summary,
            "method": METHOD,
            "date_note": self.date_note,
            "source": SOURCE,
            "loaded_at": self.loaded_at,
            "ranking": _evidence(self.ranking),
            "coverage_sql": self.coverage.sql,
        }


def _leaders(rows: list[tuple[Any, ...]], column: int) -> str:
    count = max(row[column] for row in rows)
    return " / ".join(sorted(row[0].title() for row in rows if row[column] == count)) if count else ""


def _evidence(result: QueryResult) -> dict[str, Any]:
    return {"sql": result.sql, "columns": result.columns, "rows": result.rows}


def investigate_noise(db: Database, year: int) -> NoiseInvestigation:
    if type(year) is not int or not MIN_YEAR <= year <= MAX_YEAR:
        raise ValueError(f"Enter a whole year from {MIN_YEAR} to {MAX_YEAR}.")
    start, end = dt.date(year, 1, 1), dt.date(year + 1, 1, 1)
    ranking = db.query(RANKING_SQL.format(start=start, end=end), row_limit=5)
    coverage = db.query(COVERAGE_SQL.format(start=start, end=end), row_limit=1)
    loaded = db.meta().get("service_requests", {}).get("loaded_at")
    if isinstance(loaded, dt.datetime):
        loaded_at = loaded.isoformat(sep=" ")
    elif isinstance(loaded, dt.date):
        loaded_at = loaded.isoformat()
    else:
        loaded_at = str(loaded) if loaded else None
    return NoiseInvestigation(year, ranking, coverage, loaded_at)
