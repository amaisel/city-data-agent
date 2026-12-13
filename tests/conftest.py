"""A small, made-up database built through the real load path.

The raw CSVs below have the same columns and text formats as the Socrata API
returns, so the tests exercise each table's transform. The counts are chosen
so every starter question has one clear answer; tests/test_questions.py lists
those answers.
"""

from __future__ import annotations

import csv
import datetime as dt
import itertools
import os
import stat
import sys
from pathlib import Path

import pytest

from nyc_data_agent.datasets import TABLES
from nyc_data_agent.db import Database
from nyc_data_agent.load import build_database, to_parquet

SINCE = dt.date(2024, 1, 1)


def ts(s: str) -> str:
    """Socrata's floating timestamp format."""
    return dt.datetime.fromisoformat(s).strftime("%Y-%m-%dT%H:%M:%S.000")


def write_csv(path: Path, columns: tuple[str, ...], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})


# Population by ZIP code area; 11249 is only in 11211's label.
ZIPS = [
    # modzcta, label, zcta, pop
    ("10036", "10036", "10036", 50000),
    ("10004", "10004", "10004", 3000),
    ("11105", "11105", "11105", 40000),
    ("11215", "11215", "11215", 60000),
    ("11211", "11211, 11249", "11211", 30000),
    ("11217", "11217", "11217", 20000),
    ("11201", "11201", "11201", 50000),
    ("10301", "10301", "10301", 40000),
    ("10451", "10451", "10451", 45000),
    ("99999", "99999", "", 0),
]


def service_request_rows() -> list[dict]:
    keys = itertools.count(1000)
    rows = []

    def add(n, ctype, borough, zip_, when="2025-06-01 12:00", channel="PHONE"):
        for _ in range(n):
            rows.append({
                "unique_key": str(next(keys)),
                "created_date": ts(when),
                "closed_date": ts("2025-06-02 09:00"),
                "agency": "NYPD" if ctype.startswith("Noise") else "HPD",
                "complaint_type": ctype,
                "descriptor": "Loud Music/Party",
                "location_type": "Residential Building/House",
                "incident_zip": zip_,
                "incident_address": "1 MAIN STREET",
                "borough": borough,
                "status": "Closed",
                "open_data_channel_type": channel,
                "latitude": "40.7",
                "longitude": "-73.9",
            })

    # 2025 counts by type: HEAT 10, Noise - Residential 9, Rodent 7,
    # Noise - Street/Sidewalk 6, Illegal Parking 5, Street Light Condition 2, Other 4
    add(10, "HEAT/HOT WATER", "MANHATTAN", "10036")
    add(4, "Noise - Residential", "BROOKLYN", "11215")
    add(3, "Noise - Residential", "MANHATTAN", "10036")
    add(1, "Noise - Residential", "QUEENS", "11105")
    add(1, "Noise - Residential", "Unspecified", "")
    add(2, "Noise - Street/Sidewalk", "BROOKLYN", "11211")
    add(2, "Noise - Street/Sidewalk", "QUEENS", "11105")
    add(1, "Noise - Street/Sidewalk", "BRONX", "10451")
    add(1, "Noise - Street/Sidewalk", "MANHATTAN", "10036")
    add(3, "Rodent", "MANHATTAN", "10004")
    add(3, "Rodent", "BROOKLYN", "11249")
    add(1, "Rodent", "BROOKLYN", "11215")
    add(5, "Illegal Parking", "QUEENS", "11105-1234", channel="MOBILE")
    add(2, "Street Light Condition", "STATEN ISLAND", "10301")
    # ZIPs outside NYC or malformed
    add(2, "Other", "QUEENS", "00000")
    add(1, "Other", "QUEENS", "07030")
    add(1, "Other", "QUEENS", "N/A")
    # Just outside 2025
    add(20, "Noise - Residential", "MANHATTAN", "10036", when="2024-12-31 23:59")
    add(5, "HEAT/HOT WATER", "BRONX", "10451", when="2026-01-01 00:00")
    # The API can return the same request twice across pages.
    rows.append(dict(rows[0]))
    return rows


def nypd_rows() -> tuple[list[dict], list[dict]]:
    nums = itertools.count(500000)
    current, historic = [], []

    def add(target, n, law, boro, rpt="2025-05-01", occurred="2025-04-30"):
        for _ in range(n):
            target.append({
                "cmplnt_num": str(next(nums)),
                "cmplnt_fr_dt": ts(occurred + " 00:00"),
                "rpt_dt": ts(rpt + " 00:00"),
                "ofns_desc": "BURGLARY" if law == "FELONY" else "PETIT LARCENY",
                "pd_desc": "BURGLARY,RESIDENCE,DAY",
                "law_cat_cd": law,
                "boro_nm": boro,
                "addr_pct_cd": "14",
                "prem_typ_desc": "STREET",
                "latitude": "40.75",
                "longitude": "-73.99",
            })

    # 2025 felonies by report date: BROOKLYN 2, MANHATTAN 4, QUEENS 3, BRONX 1 (10 in all)
    add(historic, 2, "FELONY", "BROOKLYN")
    add(historic, 3, "FELONY", "MANHATTAN")
    add(historic, 1, "FELONY", "MANHATTAN", rpt="2025-01-02", occurred="2024-12-30")
    add(historic, 3, "FELONY", "QUEENS")
    add(historic, 1, "FELONY", "BRONX")
    add(historic, 6, "MISDEMEANOR", "BROOKLYN")
    add(historic, 4, "FELONY", "BROOKLYN", rpt="2024-06-01", occurred="2024-06-01")
    # Happened in 2025, reported in 2026
    add(current, 2, "FELONY", "QUEENS", rpt="2026-01-03", occurred="2025-12-30")
    add(current, 3, "MISDEMEANOR", "MANHATTAN", rpt="2026-02-01", occurred="2026-02-01")
    # A complaint present in both files counts once.
    current.append(dict(historic[0]))
    return current, historic


def restaurant_rows() -> list[dict]:
    rows = []

    def add(camis, name, cuisine, boro, zip_, date, score, grade, n_rows,
            itype="Cycle Inspection / Initial Inspection"):
        for i in range(n_rows):
            rows.append({
                "camis": camis, "dba": name, "boro": boro, "zipcode": zip_,
                "cuisine_description": cuisine,
                "inspection_date": ts(date + " 00:00"),
                "action": "Violations were cited in the following area(s).",
                "violation_code": f"10{i}F" if score else "",
                "violation_description": "Non-food contact surface improperly constructed.",
                "critical_flag": "Critical" if i == 0 else "Not Critical",
                "score": str(score) if score is not None else "",
                "grade": grade, "grade_date": ts(date + " 00:00") if grade else "",
                "inspection_type": itype,
                "latitude": "40.76", "longitude": "-73.98",
            })

    # Inspections in 2025, counted once each: scores 10, 12, 28, 8, 5, 13 (mean 76/6)
    add("1", "SUNNY DINER", "American", "Manhattan", "10036", "2025-03-01", 10, "A", 2)
    add("1", "SUNNY DINER", "American", "Manhattan", "10036", "2024-05-01", 20, "", 1)
    add("2", "ASTORIA GRILL", "American", "Queens", "11105", "2025-04-02", 12, "A", 3)
    add("3", "GOLDEN WOK", "Chinese", "Brooklyn", "11215", "2025-06-01", 28, "", 1)
    add("3", "GOLDEN WOK", "Chinese", "Brooklyn", "11215", "2025-06-20", 8, "A", 1,
        itype="Cycle Inspection / Re-inspection")
    add("4", "WATERFRONT PIZZA", "Pizza", "Brooklyn", "11249", "2025-07-01", 5, "A", 1)
    add("5", "LUCKY NOODLE", "Chinese", "Brooklyn", "11211", "2024-02-01", 15, "B", 1)
    add("6", "BATTERY COFFEE", "Coffee/Tea", "Manhattan", "10004", "2025-01-15", 13, "A", 1)
    # Not yet inspected: Socrata dates these 1900-01-01.
    add("7", "NEW PLACE", "American", "Manhattan", "10036", "1900-01-01", None, "", 1)
    return rows


NTA = {"Staten Island": "St. George", "Brooklyn": "Park Slope", "Queens": "Astoria",
       "Manhattan": "Midtown", "Bronx": "Mott Haven"}


def tree_rows() -> list[dict]:
    ids = itertools.count(1)
    species = itertools.cycle(
        ["London planetree"] * 12 + ["honeylocust"] * 10 + ["pin oak"] * 7 + ["Callery pear"] * 5
    )
    rows = []

    def add(n, boro, zip_, lat=40.6, lon=-73.9, status="Alive"):
        for _ in range(n):
            alive = status == "Alive"
            rows.append({
                "tree_id": str(next(ids)), "created_at": ts("2015-08-01 00:00"), "tree_dbh": "8",
                "status": status, "health": "Good" if alive else "",
                "spc_common": next(species) if alive else "", "spc_latin": "",
                "zipcode": zip_, "boroname": boro, "nta_name": NTA[boro],
                "latitude": str(lat), "longitude": str(lon),
            })

    # Living trees: Staten Island 12, Brooklyn 10, Queens 6, Manhattan 4, Bronx 2 (34)
    add(12, "Staten Island", "10301", 40.62, -74.08)
    add(3, "Brooklyn", "11217")
    add(2, "Brooklyn", "11211")
    add(1, "Brooklyn", "11249")
    add(2, "Brooklyn", "11201")
    add(2, "Brooklyn", "11215")
    add(6, "Queens", "11105", 40.775, -73.91)
    add(2, "Bronx", "10451", 40.82, -73.92)
    # Near Times Square (40.7580, -73.9855): three living trees within 500 m...
    add(1, "Manhattan", "10036", 40.7590, -73.9850)  # about 120 m
    add(1, "Manhattan", "10036", 40.7600, -73.9870)  # about 250 m
    add(1, "Manhattan", "10036", 40.7555, -73.9880)  # about 350 m
    # ...a dead one and a stump within 500 m, and a living one about 800 m away.
    add(1, "Manhattan", "10036", 40.7585, -73.9850, status="Dead")
    add(1, "Manhattan", "10036", 40.7575, -73.9860, status="Stump")
    add(1, "Manhattan", "10036", 40.7652, -73.9855)
    return rows


def zip_rows() -> list[dict]:
    return [{"modzcta": m, "label": label, "zcta": z, "pop_est": str(p)} for m, label, z, p in ZIPS]


def build_fixture(data_dir: Path) -> Path:
    raw = data_dir / "raw"
    cols = {t.name: t.sources[0].select for t in TABLES if not t.derived}
    write_csv(raw / "service_requests" / "erm2-nwe9-0000.csv", cols["service_requests"],
              service_request_rows())
    current, historic = nypd_rows()
    write_csv(raw / "nypd_complaints" / "5uac-w243-0000.csv", cols["nypd_complaints"], current)
    write_csv(raw / "nypd_complaints" / "qgea-i56i-0000.csv", cols["nypd_complaints"], historic)
    write_csv(raw / "restaurant_inspections" / "43nn-pn8j-0000.csv", cols["restaurant_inspections"],
              restaurant_rows())
    write_csv(raw / "street_trees" / "uvpi-gqnh-0000.csv", cols["street_trees"], tree_rows())
    write_csv(raw / "zip_areas" / "pri4-ifjk-0000.csv", cols["zip_areas"], zip_rows())
    for t in TABLES:
        if not t.derived:
            to_parquet(t, raw / t.name, data_dir / "parquet" / f"{t.name}.parquet")
    db_path = data_dir / "nyc.duckdb"
    build_database(data_dir, db_path, SINCE)
    return db_path


@pytest.fixture(scope="session")
def db_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_fixture(tmp_path_factory.mktemp("data"))


@pytest.fixture
def db(db_path: Path):
    with Database(db_path) as d:
        yield d


# A stand-in for the `llm` CLI: lists tables, then answers; `llm logs` reports tokens.
FAKE_LLM = """\
import json, sys
args = sys.argv[1:]
if args[:1] == ["logs"]:
    print(json.dumps([{"input_tokens": 1200, "output_tokens": 80}]))
    sys.exit(0)
prompt = sys.stdin.read()
with open(sys.argv[0] + ".calls", "a") as f:
    f.write(json.dumps({"args": args, "prompt": prompt}) + "\\n")
if "Result of" in prompt:
    args = {"kind": "answer", "text": "9 areas.", "sql": "SELECT count(*) FROM zip_areas"}
    print("<tool_call>" + json.dumps({"name": "answer", "arguments": args}) + "</tool_call>")
else:
    print('<tool_call>{"name": "list_tables", "arguments": {}}</tool_call>')
"""


@pytest.fixture
def fake_llm(tmp_path, monkeypatch) -> Path:
    script = tmp_path / "llm"
    script.write_text(f"#!{sys.executable}\n" + FAKE_LLM)
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    return script
