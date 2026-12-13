import datetime as dt
import urllib.parse

from nyc_data_agent.datasets import SERVICE_REQUESTS, default_since
from nyc_data_agent.load import soql_url


def test_default_since_is_two_years_back():
    assert default_since(dt.date(2026, 12, 13)) == dt.date(2024, 1, 1)


def test_soql_url_pages_in_a_stable_order():
    url = soql_url(SERVICE_REQUESTS.sources[0], dt.date(2024, 1, 1), offset=500_000)
    params = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    assert url.startswith("https://data.cityofnewyork.us/resource/erm2-nwe9.csv?")
    assert params["$order"] == ":id"
    assert params["$offset"] == "500000"
    assert params["$where"] == "created_date >= '2024-01-01'"
    assert "complaint_type" in params["$select"]


def test_tables_and_row_counts(db):
    names = [n for n, _, _ in db.tables()]
    assert names == [
        "nypd_complaints", "restaurant_inspections", "service_requests",
        "street_trees", "zip_areas", "zip_lookup",
    ]
    meta = db.meta()
    assert meta["service_requests"]["row_filter"] == "created_date >= '2024-01-01'"
    assert "erm2-nwe9" in meta["service_requests"]["source"]


def test_duplicates_across_pages_and_files_are_dropped(db):
    assert db.query("SELECT count(*) - count(DISTINCT unique_key) FROM service_requests").rows == [(0,)]
    assert db.query("SELECT count(*) - count(DISTINCT cmplnt_num) FROM nypd_complaints").rows == [(0,)]


def test_values_are_typed_and_cleaned(db):
    types = {name: typ for name, typ, _ in db.columns("service_requests")}
    assert types["created_date"] == "TIMESTAMP"
    assert types["latitude"] == "DOUBLE"
    zips = {r[0] for r in db.query("SELECT DISTINCT incident_zip FROM service_requests").rows}
    assert "11105" in zips and "11105-1234" not in zips and "N/A" not in zips
    boroughs = {r[0] for r in db.query("SELECT DISTINCT borough FROM service_requests").rows}
    assert "UNSPECIFIED" in boroughs
    # Not-yet-inspected restaurants carry a 1900 date in the source.
    res = db.query("SELECT inspection_date FROM restaurant_inspections WHERE camis = '7'")
    assert res.rows == [(None,)]


def test_zip_lookup_includes_label_only_zips(db):
    assert db.query("SELECT modzcta FROM zip_lookup WHERE zip = '11249'").rows == [("11211",)]
    assert db.query("SELECT count(*) - count(DISTINCT zip) FROM zip_lookup").rows == [(0,)]
    assert db.query("SELECT count(*) FROM zip_areas WHERE modzcta = '99999'").rows == [(0,)]
    assert db.query("SELECT borough FROM zip_areas WHERE modzcta = '10301'").rows == [("Staten Island",)]


def test_columns_have_comments_for_the_model(db):
    comments = {name: c for name, _, c in db.columns("restaurant_inspections")}
    assert "count(DISTINCT camis)" in comments["camis"]
    assert all(comments.values())
