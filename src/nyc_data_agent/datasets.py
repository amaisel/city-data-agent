"""The NYC Open Data tables the agent can query.

Each table is pulled from the Socrata API as CSV with every value as text, then
typed and cleaned by one SELECT over the raw files (`transform`). The same
SELECT runs in the tests over small hand-written CSVs, so the build path the
agent depends on is covered without network access.

Column descriptions become DuckDB column comments, which `describe_table`
shows to the model.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

NYC_API = "https://data.cityofnewyork.us/resource"


@dataclass(frozen=True)
class Source:
    """One Socrata dataset and the rows to take from it."""

    dataset_id: str
    select: tuple[str, ...]
    # SoQL filter. `{since}` becomes the load's start date.
    where: str | None = None

    @property
    def page_url(self) -> str:
        return f"https://data.cityofnewyork.us/d/{self.dataset_id}"


@dataclass(frozen=True)
class Table:
    name: str
    description: str
    sources: tuple[Source, ...]
    # SELECT over `raw` (all VARCHAR columns) that types and cleans the rows.
    transform: str
    columns: dict[str, str] = field(default_factory=dict)
    # Built from other tables after they load, not downloaded.
    derived: bool = False


def default_since(today: dt.date | None = None) -> dt.date:
    """January 1 two years back: with today in 2026, 2024-01-01."""
    today = today or dt.date.today()
    return dt.date(today.year - 2, 1, 1)


_TS = "TRY_CAST({c} AS TIMESTAMP) AS {c}"
_DATE = "TRY_CAST({c} AS DATE) AS {c}"
_DBL = "TRY_CAST({c} AS DOUBLE) AS {c}"


def _ts(c: str) -> str:
    return _TS.format(c=c)


def _date(c: str) -> str:
    return _DATE.format(c=c)


def _dbl(c: str) -> str:
    return _DBL.format(c=c)


def _zip(c: str) -> str:
    """First five characters when they are all digits, else NULL."""
    return f"CASE WHEN regexp_full_match(left(trim({c}), 5), '[0-9]{{5}}') THEN left(trim({c}), 5) END AS {c}"


def _coord(c: str) -> str:
    """Socrata uses 0 for a missing coordinate in some datasets."""
    return f"NULLIF(TRY_CAST({c} AS DOUBLE), 0) AS {c}"


SERVICE_REQUESTS = Table(
    name="service_requests",
    description="NYC 311 service requests (complaints and requests for city services), one row per request.",
    sources=(
        Source(
            "erm2-nwe9",
            (
                "unique_key", "created_date", "closed_date", "agency", "complaint_type",
                "descriptor", "location_type", "incident_zip", "incident_address", "borough",
                "status", "open_data_channel_type", "latitude", "longitude",
            ),
            where="created_date >= '{since}'",
        ),
    ),
    transform=f"""
        SELECT
            TRY_CAST(unique_key AS BIGINT) AS unique_key,
            {_ts("created_date")},
            {_ts("closed_date")},
            agency, complaint_type, descriptor, location_type,
            {_zip("incident_zip")},
            incident_address,
            upper(trim(borough)) AS borough,
            status, open_data_channel_type,
            {_coord("latitude")}, {_coord("longitude")}
        FROM raw
        QUALIFY row_number() OVER (PARTITION BY unique_key) = 1
    """,
    columns={
        "unique_key": "Unique id of the request.",
        "created_date": "When the request was made (local NYC time).",
        "closed_date": "When the request was closed; NULL while open.",
        "agency": "Short code of the city agency that handled it, e.g. NYPD, DSNY, DOHMH, HPD.",
        "complaint_type": "Category, e.g. 'Noise - Residential', 'Rodent', 'HEAT/HOT WATER'.",
        "descriptor": "Detail within the complaint type.",
        "location_type": "Kind of place, e.g. 'Residential Building/House', 'Street/Sidewalk'.",
        "incident_zip": "Five-digit ZIP code of the incident; NULL when missing or malformed.",
        "incident_address": "Street address of the incident, when given.",
        "borough": "MANHATTAN, BROOKLYN, QUEENS, BRONX, STATEN ISLAND or UNSPECIFIED.",
        "status": "e.g. Closed, Open, In Progress.",
        "open_data_channel_type": "How it was submitted: PHONE, ONLINE, MOBILE, UNKNOWN, OTHER.",
        "latitude": "WGS84 latitude; NULL when missing.",
        "longitude": "WGS84 longitude; NULL when missing.",
    },
)

RESTAURANT_INSPECTIONS = Table(
    name="restaurant_inspections",
    description=(
        "DOHMH restaurant inspection results. One row per violation cited at an inspection, "
        "so an inspection with three violations has three rows; score and grade repeat on each. "
        "Restaurants not yet inspected have one row with a NULL inspection_date. "
        "Only restaurants active at load time are included, so past years miss ones that have closed."
    ),
    sources=(
        Source(
            "43nn-pn8j",
            (
                "camis", "dba", "boro", "zipcode", "cuisine_description", "inspection_date",
                "action", "violation_code", "violation_description", "critical_flag", "score",
                "grade", "grade_date", "inspection_type", "latitude", "longitude",
            ),
        ),
    ),
    transform=f"""
        SELECT
            camis, dba,
            NULLIF(boro, '0') AS boro,
            {_zip("zipcode")},
            cuisine_description,
            CASE WHEN TRY_CAST(inspection_date AS DATE) > DATE '1901-01-01'
                 THEN TRY_CAST(inspection_date AS DATE) END AS inspection_date,
            action, violation_code, violation_description, critical_flag,
            TRY_CAST(score AS INTEGER) AS score,
            NULLIF(grade, '') AS grade,
            {_date("grade_date")},
            inspection_type,
            {_coord("latitude")}, {_coord("longitude")}
        FROM raw
    """,
    columns={
        "camis": "Unique id of the restaurant. Count restaurants with count(DISTINCT camis).",
        "dba": "Restaurant name ('doing business as').",
        "boro": "Manhattan, Brooklyn, Queens, Bronx or Staten Island.",
        "zipcode": "Five-digit ZIP code of the restaurant.",
        "cuisine_description": "Cuisine, e.g. 'American', 'Chinese', 'Pizza', 'Coffee/Tea'.",
        "inspection_date": "Date of the inspection; NULL for restaurants not yet inspected.",
        "action": "What the inspection led to, e.g. 'Violations were cited...'.",
        "violation_code": "Code of the violation on this row; NULL when none was cited.",
        "violation_description": "Text of the violation on this row.",
        "critical_flag": "'Critical', 'Not Critical' or 'Not Applicable'.",
        "score": "Inspection score; lower is better (0-13 earns an A). Repeats on every row of an inspection.",
        "grade": "Letter grade from the inspection: A, B, C, N (not yet graded), P or Z (pending). Often NULL.",
        "grade_date": "Date the grade was issued.",
        "inspection_type": "Program and kind, e.g. 'Cycle Inspection / Initial Inspection'.",
        "latitude": "WGS84 latitude; NULL when missing.",
        "longitude": "WGS84 longitude; NULL when missing.",
    },
)

_NYPD_COLUMNS = (
    "cmplnt_num", "cmplnt_fr_dt", "rpt_dt", "ofns_desc", "pd_desc", "law_cat_cd", "boro_nm",
    "addr_pct_cd", "prem_typ_desc", "latitude", "longitude",
)

NYPD_COMPLAINTS = Table(
    name="nypd_complaints",
    description=(
        "Crimes reported to the NYPD (felonies, misdemeanors and violations), one row per complaint. "
        "Combines the current-year and historic datasets from the load's start date on."
    ),
    sources=(
        Source("5uac-w243", _NYPD_COLUMNS, where="rpt_dt >= '{since}'"),
        Source("qgea-i56i", _NYPD_COLUMNS, where="rpt_dt >= '{since}'"),
    ),
    transform=f"""
        SELECT
            cmplnt_num,
            {_date("cmplnt_fr_dt")},
            {_date("rpt_dt")},
            ofns_desc, pd_desc, law_cat_cd,
            upper(trim(boro_nm)) AS boro_nm,
            TRY_CAST(addr_pct_cd AS INTEGER) AS addr_pct_cd,
            prem_typ_desc,
            {_coord("latitude")}, {_coord("longitude")}
        FROM raw
        QUALIFY row_number() OVER (PARTITION BY cmplnt_num) = 1
    """,
    columns={
        "cmplnt_num": "Unique id of the complaint.",
        "cmplnt_fr_dt": "Date the crime happened (or started).",
        "rpt_dt": "Date the crime was reported to the police.",
        "ofns_desc": "Offense, e.g. 'PETIT LARCENY', 'FELONY ASSAULT', 'BURGLARY'.",
        "pd_desc": "More detailed internal classification.",
        "law_cat_cd": "Level of offense: FELONY, MISDEMEANOR or VIOLATION.",
        "boro_nm": "MANHATTAN, BROOKLYN, QUEENS, BRONX or STATEN ISLAND.",
        "addr_pct_cd": "Number of the precinct where it happened.",
        "prem_typ_desc": "Kind of place, e.g. 'STREET', 'RESIDENCE - APT. HOUSE'.",
        "latitude": "WGS84 latitude; NULL when missing.",
        "longitude": "WGS84 longitude; NULL when missing.",
    },
)

STREET_TREES = Table(
    name="street_trees",
    description="The 2015 Street Tree Census: every street tree the city counted in 2015-2016, one row per tree.",
    sources=(
        Source(
            "uvpi-gqnh",
            (
                "tree_id", "created_at", "tree_dbh", "status", "health", "spc_common",
                "spc_latin", "zipcode", "boroname", "nta_name", "latitude", "longitude",
            ),
        ),
    ),
    transform=f"""
        SELECT
            TRY_CAST(tree_id AS BIGINT) AS tree_id,
            coalesce(TRY_CAST(created_at AS DATE), try_strptime(created_at, '%m/%d/%Y')::DATE) AS created_at,
            TRY_CAST(tree_dbh AS INTEGER) AS tree_dbh,
            status, health, spc_common, spc_latin,
            {_zip("zipcode")},
            boroname AS borough, nta_name,
            {_coord("latitude")}, {_coord("longitude")}
        FROM raw
    """,
    columns={
        "tree_id": "Unique id of the tree.",
        "created_at": "Date the tree was surveyed (2015 or 2016).",
        "tree_dbh": "Trunk diameter at breast height, in inches.",
        "status": "Alive, Dead or Stump.",
        "health": "Good, Fair or Poor for living trees; NULL otherwise.",
        "spc_common": "Common species name, e.g. 'London planetree', 'honeylocust'.",
        "spc_latin": "Latin species name.",
        "zipcode": "Five-digit ZIP code of the tree.",
        "borough": "Manhattan, Brooklyn, Queens, Bronx or Staten Island.",
        "nta_name": "Neighborhood (2010 Neighborhood Tabulation Area) name.",
        "latitude": "WGS84 latitude.",
        "longitude": "WGS84 longitude.",
    },
)

# Borough from the ZIP prefix. NYC's ZIP ranges don't overlap across boroughs.
_BOROUGH_FROM_ZIP = """
    CASE
        WHEN modzcta BETWEEN '10000' AND '10299' THEN 'Manhattan'
        WHEN modzcta BETWEEN '10300' AND '10399' THEN 'Staten Island'
        WHEN modzcta BETWEEN '10400' AND '10499' THEN 'Bronx'
        WHEN modzcta BETWEEN '11200' AND '11299' THEN 'Brooklyn'
        ELSE 'Queens'
    END
"""

ZIP_AREAS = Table(
    name="zip_areas",
    description=(
        "NYC ZIP code areas (Modified ZIP Code Tabulation Areas, MODZCTA) with population estimates. "
        "Several small ZIP codes are merged into one area; use zip_lookup to map any ZIP code to its area."
    ),
    sources=(Source("pri4-ifjk", ("modzcta", "label", "zcta", "pop_est")),),
    transform=f"""
        SELECT
            modzcta,
            label,
            {_BOROUGH_FROM_ZIP} AS borough,
            TRY_CAST(pop_est AS INTEGER) AS pop_est,
            zcta
        FROM raw
        WHERE modzcta <> '99999'
    """,
    columns={
        "modzcta": "Five-digit id of the ZIP code area (a ZIP code).",
        "label": "The ZIP codes the area covers, comma-separated, e.g. '10001, 10118'.",
        "borough": "Manhattan, Brooklyn, Queens, Bronx or Staten Island.",
        "pop_est": "Estimated residents (2014-2018 ACS 5-year estimate).",
        "zcta": "Census ZIP Code Tabulation Areas in the area, comma-separated.",
    },
)

# Every ZIP code named in an area's zcta or label list maps to that area. Newer
# ZIPs such as 11249 appear only in the label. A ZIP listed by two areas goes to
# the one whose census list (zcta) has it, so each ZIP maps to one area.
ZIP_LOOKUP = Table(
    name="zip_lookup",
    description="Maps every NYC ZIP code to the ZIP code area (zip_areas.modzcta) that contains it.",
    sources=(),
    derived=True,
    transform="""
        WITH listed AS (
            SELECT modzcta, trim(unnest(string_split(coalesce(zcta, ''), ','))) AS zip, 0 AS pref
            FROM zip_areas
            UNION ALL
            SELECT modzcta, trim(unnest(string_split(coalesce(label, ''), ','))) AS zip, 1 AS pref
            FROM zip_areas
        )
        SELECT zip, modzcta
        FROM listed
        WHERE regexp_full_match(zip, '[0-9]{5}')
        QUALIFY row_number() OVER (PARTITION BY zip ORDER BY pref, modzcta) = 1
    """,
    columns={
        "zip": "A five-digit ZIP code.",
        "modzcta": "The ZIP code area that contains it (joins to zip_areas.modzcta).",
    },
)

TABLES: tuple[Table, ...] = (
    SERVICE_REQUESTS,
    RESTAURANT_INSPECTIONS,
    NYPD_COMPLAINTS,
    STREET_TREES,
    ZIP_AREAS,
    ZIP_LOOKUP,
)


def table(name: str) -> Table:
    for t in TABLES:
        if t.name == name:
            return t
    raise KeyError(name)
