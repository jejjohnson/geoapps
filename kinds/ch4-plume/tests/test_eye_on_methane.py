"""The Eye on Methane (MARS) importer, against a fixture that follows the published columns.

The fixture's rows are invented (source ids TST…); they only exercise the column
mapping from https://methanedata.unep.org/dict-mars-plumes.
"""

import io
import json
import zipfile
from pathlib import Path

import pytest

from geoapps_ch4_plume.steps.eye_on_methane import read_records, to_detection

FIXTURE = Path(__file__).parent / "data" / "eye_on_methane_fixture.csv"


def test_reads_csv_with_bom_and_normalizes_headers():
    rows, _ = read_records(FIXTURE.read_bytes(), FIXTURE.name)
    assert len(rows) == 6
    assert "id_plume" in rows[0]  # the BOM is stripped from the first header


def test_reads_csv_inside_zip_and_skips_other_members():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("readme.txt", "not data")
        z.writestr("other.csv", "a,b\n1,2\n")  # no id_plume column: ignored
        z.writestr("unep_methanedata_detected_plumes.csv", FIXTURE.read_bytes())
        z.writestr("unep_methanedata_detected_sources.csv", "source_id,source_type\nTST001,Flare\n")
    plumes, sources = read_records(buf.getvalue(), "plumes.zip")
    assert len(plumes) == 6
    assert sources == {"TST001": {"source_id": "TST001", "source_type": "Flare"}}


def test_reads_the_column_names_of_older_releases():
    text = FIXTURE.read_text(encoding="utf-8-sig")
    old = text.replace("source_id", "source_name", 1).replace("plume_date_utc", "tile_date", 1)
    assert read_records(old.encode(), "old.csv") == read_records(text.encode(), "new.csv")


def test_reads_geojson_points():
    fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-103.48, 31.87]},
                "properties": {
                    "id_plume": "g1",
                    "plume_date_utc": "2025-05-01T00:00:00Z",
                    "ch4_fluxrate": 800,
                },
            }
        ],
    }
    (rec,), _ = read_records(json.dumps(fc).encode(), "plumes.geojson")
    assert (rec["lon"], rec["lat"]) == (-103.48, 31.87)


def test_mapping_of_one_record():
    rows, _ = read_records(FIXTURE.read_bytes(), FIXTURE.name)
    d = to_detection(rows[0], p_assumed=0.95)
    assert d["record_id"] == "fixture-0001" and d["mars_source_id"] == "TST001"
    assert d["sensor"] == "Sentinel-2 (ESA)" and d["scene_id"] == "S2A_FIXTURE_20250501"
    assert d["marks"] == {
        "p": 0.95,
        "q_kg_h": 1200.0,
        "q_sigma_kg_h": 400.0,
        "wind_u_m_s": 3.1,
        "wind_v_m_s": 0.4,
        "wind_speed_m_s": 3.13,
    }
    assert d["attrs"]["notified"] is True and d["attrs"]["actionable"] == "Yes"
    assert d["observed_at"].isoformat() == "2025-05-01T17:20:00+00:00"
    # an unquantified plume keeps no flux rather than a zero
    assert "q_kg_h" not in to_detection(rows[3], 0.95)["marks"]
    for bad, msg in ((rows[4], "lat/lon"), (rows[5], "plume_date_utc")):
        with pytest.raises(ValueError, match=msg):
            to_detection(bad, 0.95)


def _feature(pid, geometry, **props):
    base = {
        "id_plume": pid,
        "source_id": "TST010",
        "satellite": "EMIT (NASA)",
        "plume_date_utc": "2025-08-01T19:05:00Z",
        "ch4_fluxrate": 1500,
        "ch4_fluxrate_std": 400,
        "country": "Testland",
        "sector": "Oil and Gas",
    }
    return {"type": "Feature", "geometry": geometry, "properties": {**base, **props}}


OUTLINE = {
    "type": "Polygon",
    "coordinates": [
        [[-103.481, 31.870], [-103.470, 31.873], [-103.468, 31.869], [-103.481, 31.870]]
    ],
}


def test_geojson_outline_is_the_geometry_and_lat_lon_the_origin():
    fc = {
        "type": "FeatureCollection",
        "features": [
            _feature("g1", OUTLINE, lat=31.870, lon=-103.481),
            # outline and source point together in one collection
            _feature(
                "g2",
                {
                    "type": "GeometryCollection",
                    "geometries": [OUTLINE, {"type": "Point", "coordinates": [-103.481, 31.870]}],
                },
            ),
            # outline only: the origin falls back to the outline's centre, and says so
            _feature("g3", OUTLINE),
        ],
    }
    records, _ = read_records(json.dumps(fc).encode(), "plumes.geojson")
    rows = [to_detection(r, 0.95) for r in records]
    assert [r["outline"]["type"] for r in rows] == ["Polygon"] * 3
    assert (rows[0]["lon"], rows[0]["lat"]) == (-103.481, 31.87) and "origin_from" not in rows[0][
        "attrs"
    ]
    assert (rows[1]["lon"], rows[1]["lat"]) == (-103.481, 31.87)
    assert rows[2]["attrs"]["origin_from"] == "outline_centroid"
    # the CSV has no outline: the source point is the geometry
    csv_row = to_detection(read_records(FIXTURE.read_bytes(), FIXTURE.name)[0][0], 0.95)
    assert csv_row["outline"] is None
