import datetime as dt
import urllib.parse

import pytest

from nyc_data_agent import load
from nyc_data_agent.datasets import SERVICE_REQUESTS, Source, Table, default_since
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


def _fake_pages(monkeypatch, pages, expected):
    """Serve `pages` (row counts, consumed in order) from a fake _get."""
    calls = []

    def fake_get(url, dest):
        rows = pages.pop(0)
        dest.write_text("a\n" + "1\n" * rows)
        calls.append(rows)
        return rows

    monkeypatch.setattr(load, "PAGE_SIZE", 10)
    monkeypatch.setattr(load, "_get", fake_get)
    monkeypatch.setattr(load, "_count_rows", lambda p: p.read_text().count("\n") - 1)
    monkeypatch.setattr(load, "_expected_rows", lambda source, since: expected)
    return calls


def _one_source_table():
    return Table(name="t", description="", columns={}, transform="",
                 sources=(Source(dataset_id="abcd-1234", select=("a",)),))


def test_download_stops_at_a_short_last_page(tmp_path, monkeypatch):
    calls = _fake_pages(monkeypatch, [10, 10, 4], expected=24)
    raw = load.download(_one_source_table(), tmp_path, dt.date(2024, 1, 1))
    assert calls == [10, 10, 4]
    assert sorted(p.name for p in raw.glob("*.csv")) == [
        "abcd-1234-0000.csv", "abcd-1234-0001.csv", "abcd-1234-0002.csv"]


def test_download_refetches_a_cut_off_page(tmp_path, monkeypatch):
    # Page 1 is cut off at 6 rows; the count says there are 24, so it is fetched again.
    calls = _fake_pages(monkeypatch, [10, 6, 10, 4], expected=24)
    raw = load.download(_one_source_table(), tmp_path, dt.date(2024, 1, 1))
    assert calls == [10, 6, 10, 4]
    assert len(list(raw.glob("*.csv"))) == 3
    assert [p.name for p in raw.glob("*.short-*")] == ["abcd-1234-0001.short-0"]


def test_download_gives_up_on_a_page_that_stays_short(tmp_path, monkeypatch):
    _fake_pages(monkeypatch, [10, 6, 6, 6], expected=24)
    with pytest.raises(RuntimeError, match="came back short"):
        load.download(_one_source_table(), tmp_path, dt.date(2024, 1, 1))
