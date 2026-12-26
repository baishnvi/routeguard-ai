"""Django serves the built React app next to the API."""

import pytest
from django.test import Client


@pytest.fixture
def built(tmp_path, settings):
    """A stand-in for the output of `npm run build`."""
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<div id=root></div>")
    (tmp_path / "assets" / "index-Ab12_-9z.js").write_text("app()")
    settings.FRONTEND_DIST = settings.WHITENOISE_ROOT = tmp_path


@pytest.mark.parametrize("path", ["/", "/some/page", "/some/page/"])
def test_homepage_and_page_refresh(built, path):
    response = Client().get(path)
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    assert response["Cache-Control"] == "max-age=0, public"
    assert b"id=root" in b"".join(response.streaming_content)


def test_hashed_assets_are_cached_for_good(built):
    response = Client().get("/assets/index-Ab12_-9z.js")
    assert response.status_code == 200
    assert "javascript" in response["Content-Type"]
    assert "immutable" in response["Cache-Control"]


def test_a_missing_asset_is_a_404_not_the_page(built):
    assert Client().get("/assets/old-12345678.js").status_code == 404


@pytest.mark.parametrize("path", ["/api", "/api/", "/api/nope/", "/api/health/nope"])
def test_unknown_api_addresses_stay_json(built, path):
    response = Client().get(path)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_map_tile_servers_receive_a_referer(built):
    assert Client().get("/")["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_unbuilt_frontend_points_to_the_dev_server(settings, tmp_path):
    settings.FRONTEND_DIST = tmp_path / "missing"
    response = Client().get("/")
    assert response.status_code == 404
    assert b"localhost:5173" in response.content
