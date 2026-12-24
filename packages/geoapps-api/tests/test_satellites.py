"""The Satellites app's routes, over catalogs that are stand-ins (#104)."""

from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from geoapps_api import catalogs
from geoapps_api.deps import get_config
from geoapps_api.main import app
from geoapps_core.config import InstanceConfig

PERMIAN = "-104,31,-102,33"
WINDOW = {"t0": "2026-12-01", "t1": "2026-12-21"}
SOURCES = [
    {"name": "pc", "url": "https://stac.example", "licence": "open", "description": "A catalog"},
    {"name": "nasa", "kind": "gibs", "url": "https://gibs.example"},
    {"name": "eumetsat", "kind": "wms", "url": "https://view.example/geoserver/ows"},
    {"name": "cmr", "kind": "cmr", "url": "https://cmr.example"},
]
SATELLITES = [
    {"name": "Sentinel-2", "source": "pc", "layer": "s2"},
    {
        "name": "Landsat 8 and 9",
        "sensor": "Landsat",
        "source": "pc",
        "layer": "l9",
        "tilejson": "https://t.example/{item}?a=b",
    },
    {"name": "MODIS", "source": "nasa", "layer": "Terra", "format": "jpg"},
    {"name": "GOES-East", "source": "nasa", "layer": "Geo", "max_zoom": 7, "longitude": -75.2},
    {"name": "MTG", "source": "eumetsat", "layer": "mtg_fd:rgb", "longitude": 0},
]


@pytest.fixture()
def client():
    config = InstanceConfig.model_validate({"sources": SOURCES, "satellites": SATELLITES})
    app.dependency_overrides[get_config] = lambda: config
    yield TestClient(app)
    app.dependency_overrides.clear()


def available(client, name: str, bbox: str = PERMIAN, **params):
    return client.get(
        f"/api/satellites/{name}/available", params={"bbox": bbox, **WINDOW, **params}
    )


def item(id: str, t: str, cloud: float | None = None, **assets) -> dict:
    geometry = {"type": "Point", "coordinates": [-103, 32]}
    properties = {"datetime": t, "eo:cloud_cover": cloud}
    return {"id": id, "geometry": geometry, "properties": properties, "assets": assets}


class _Catalog:
    """Stands in for pystac-client's: gives back its items and keeps what it was asked."""

    def __init__(self, *items):
        self.items, self.asked = items, {}

    def conforms_to(self, _):
        return True

    def search(self, **asked):
        self.asked = asked
        return self

    def items_as_dicts(self):
        return iter(self.items[: self.asked["max_items"]])


def test_scenes_of_one_overpass_come_together_newest_first(client, monkeypatch):
    tiles = {"href": "https://stac.example/tilejson.json", "type": "application/json"}
    catalog = _Catalog(
        item("b1", "2026-12-15T17:41:00Z", 10, tilejson=tiles),
        item("b2", "2026-12-15T17:41:20Z", 30, tilejson=tiles),
        item("a", "2026-12-10T17:41:00Z"),
    )
    monkeypatch.setattr(catalogs, "stac_client", lambda url: catalog)
    got = available(client, "Sentinel-2").json()
    assert [[s["id"] for s in p["scenes"]] for p in got["passes"]] == [["b1", "b2"], ["a"]]
    assert [p["cloud"] for p in got["passes"]] == [20, None]
    assert got["passes"][0]["scenes"][0]["tilejson"] == tiles["href"]
    assert not got["more"]
    assert catalog.asked["bbox"] == (-104, 31, -102, 33)
    assert [str(t) for t in catalog.asked["datetime"]] == [
        "2026-12-01 00:00:00+00:00",
        "2026-12-20 23:59:59+00:00",
    ]


def test_a_full_answer_keeps_the_newest_and_says_there_are_more(client, monkeypatch):
    days = [item(f"d{d}", f"2026-12-{d}T12:00:00Z") for d in (13, 12, 11, 10)]
    monkeypatch.setattr(catalogs, "stac_client", lambda url: _Catalog(*days))
    got = available(client, "Sentinel-2", limit=3).json()
    assert [p["scenes"][0]["id"] for p in got["passes"]] == ["d13", "d12", "d11"]
    assert got["more"]


def test_a_scene_s_tiles_can_be_where_the_config_says(client, monkeypatch):
    monkeypatch.setattr(
        catalogs, "stac_client", lambda url: _Catalog(item("L/9", "2026-12-15T17:41:00Z"))
    )
    got = available(client, "Landsat 8 and 9").json()
    assert got["passes"][0]["scenes"][0]["tilejson"] == "https://t.example/L%2F9?a=b"


def test_a_preview_is_a_picture_a_browser_can_fetch(client, monkeypatch):
    scenes = [
        item("s3", "2026-12-15T01:00:00Z", thumbnail={"href": "s3://bucket/a.jpg", "type": "image/jpeg"}),
        item("tif", "2026-12-14T01:00:00Z", thumbnail={"href": "https://x/a.tif", "type": "image/tiff"}),
        item("ok", "2026-12-13T01:00:00Z", ql={"href": "https://x/a.png", "type": "image/png", "roles": ["overview"]}),
    ]  # fmt: skip
    monkeypatch.setattr(catalogs, "stac_client", lambda url: _Catalog(*scenes))
    got = available(client, "Sentinel-2").json()
    assert [p["scenes"][0]["preview"] for p in got["passes"]] == [None, None, "https://x/a.png"]


# as GIBS answers: its own names in no namespace
GIBS = """<Domains xmlns:ows="http://www.opengis.net/ows/1.1">
  <DimensionDomain><ows:Identifier>time</ows:Identifier>
    <Domain>2026-11-30/2026-12-05/P1D,2026-12-08/2026-12-30/P1D</Domain><Size>2</Size>
  </DimensionDomain></Domains>"""
WMS = """<WMS_Capabilities xmlns="http://www.opengis.net/wms"><Capability><Layer><Layer>
  <Dimension name="time" default="current">2026-12-20T23:00:00Z/2026-12-21T09:00:00Z/PT10M</Dimension>
  </Layer></Layer></Capability></WMS_Capabilities>"""


@pytest.fixture()
def fetched(monkeypatch) -> list[str]:
    urls: list[str] = []

    def get(url: str) -> ElementTree.Element:
        urls.append(url)
        return ElementTree.fromstring(GIBS if "gibs" in url else WMS)

    monkeypatch.setattr(catalogs, "_get", get)
    return urls


def test_frames_come_as_spans_cut_to_the_window(client, fetched):
    got = available(client, "MODIS").json()
    assert [(s["start"][:10], s["end"][:10], s["every_s"]) for s in got["spans"]] == [
        ("2026-12-01", "2026-12-05", 86400),
        ("2026-12-08", "2026-12-20", 86400),
    ]
    assert fetched == [
        "https://gibs.example/wmts/epsg3857/best/1.0.0/Terra/default/GoogleMapsCompatible_Level9"
        "/all/2026-12-01T00:00:00Z--2026-12-21T00:00:00Z.xml"
    ]


def test_a_wms_is_asked_about_one_layer(client, fetched):
    got = available(client, "MTG", bbox="50,35,60,42").json()
    assert (got["spans"][0]["start"], got["spans"][0]["end"]) == (
        "2026-12-20T23:00:00Z",
        "2026-12-20T23:50:00Z",
    )
    assert fetched[0].startswith("https://view.example/geoserver/mtg_fd/rgb/ows?service=WMS")


def test_a_place_out_of_a_disk_is_said_to_be_and_nothing_is_asked(client, fetched):
    assert available(client, "GOES-East", bbox="50,35,60,42").json()["in_view"] is False
    assert fetched == []
    assert available(client, "GOES-East").json()["in_view"] is True


def test_the_list_says_how_to_draw_each(client):
    s2, landsat, modis, goes, mtg = client.get("/api/satellites").json()
    assert [(s["sensor"], s["on_map"]) for s in (s2, landsat, modis)] == [
        ("Sentinel-2", False),
        ("Landsat", True),
        ("MODIS", True),
    ]
    assert (s2["kind"], s2["tiles"], s2["credit"]) == ("scenes", None, "A catalog · open")
    assert modis["tiles"] == (
        "https://gibs.example/wmts/epsg3857/best/Terra/default/{time}"
        "/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg"
    )
    assert (modis["whole_days"], goes["whole_days"]) == (True, False)
    assert "layers=mtg_fd%3Argb" in mtg["tiles"]
    assert mtg["tiles"].endswith("&time={time}&bbox={bbox-epsg-3857}")


def test_what_goes_wrong_is_said(client, monkeypatch):
    def down(url):
        raise OSError("no route")

    monkeypatch.setattr(catalogs, "stac_client", down)
    r = available(client, "Sentinel-2")
    assert (r.status_code, r.json()["detail"]) == (502, "catalog 'pc' failed: no route")
    assert available(client, "Sputnik").status_code == 404


@pytest.mark.parametrize(
    ("satellites", "says"),
    [
        ([{"name": "x", "source": "nowhere", "layer": "a"}], "no source named 'nowhere'"),
        ([{"name": "x", "source": "cmr", "layer": "a"}], "has no viewer"),
        ([{"name": "x", "source": "pc", "layer": "a"}] * 2, "share a name"),
    ],
)
def test_a_satellite_the_viewer_cannot_show_is_refused(satellites, says):
    with pytest.raises(ValidationError, match=says):
        InstanceConfig.model_validate({"sources": SOURCES, "satellites": satellites})


def test_a_view_across_the_date_line_is_searched_on_both_sides(client, monkeypatch):
    asked = []

    class Fiji(_Catalog):
        def search(self, **kwargs):
            asked.append(kwargs["bbox"])
            return super().search(**kwargs)

    monkeypatch.setattr(
        catalogs, "stac_client", lambda url: Fiji(item("a", "2026-12-15T22:00:00Z"))
    )
    got = available(client, "Sentinel-2", bbox="176,-20,184,-14").json()
    assert asked == [(176, -20, 180, -14), (-180, -20, -176, -14)]
    assert [len(p["scenes"]) for p in got["passes"]] == [1]


def test_a_fill_value_is_no_cloud_cover(client, monkeypatch):
    scenes = [item("a", "2026-12-15T17:41:00Z", -1), item("b", "2026-12-15T17:41:20Z", 30)]
    monkeypatch.setattr(catalogs, "stac_client", lambda url: _Catalog(*scenes))
    assert available(client, "Sentinel-2").json()["passes"][0]["cloud"] == 30


@pytest.mark.parametrize("bbox", ["1,2,1,3", "1,2,inf,3", "nan,2,3,4", "10,95,20,97", "here"])
def test_a_box_that_is_none_is_refused(client, bbox):
    assert available(client, "Sentinel-2", bbox=bbox).status_code == 422
