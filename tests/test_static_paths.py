"""The page route serves files of the built web app and nothing else, whatever the address says."""
import pytest

from washeej import config

pytestmark = pytest.mark.skipif(not (config.ROOT / "web" / "dist" / "index.html").exists(), reason="web app not built")

ESCAPES = ["/%2e%2e/%2e%2e/pyproject.toml", "/..%2f..%2fpyproject.toml", "/%2e%2e%2f%2e%2e%2fpyproject.toml",
           "/%2e%2e%5c%2e%2e%5cpyproject.toml", "/..%5c..%5cpyproject.toml", "/fonts/%2e%2e/%2e%2e/%2e%2e/pyproject.toml"]


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from washeej.api import server
    return TestClient(server.app, base_url="http://testserver")


@pytest.mark.parametrize("path", ESCAPES + ["/" + "%2e%2e/" * 12 + "Windows/win.ini"])
def test_no_address_reads_a_file_outside_the_web_folder(client, path):
    r = client.get(path)
    assert "[project]" not in r.text and "[fonts]" not in r.text


def test_an_absolute_path_is_not_served(client):
    target = (config.ROOT / "pyproject.toml").as_posix()
    assert "[project]" not in client.get("/" + target.replace(":", "%3a").replace("/", "%2f")).text


def test_pages_and_built_files_are_still_served(client):
    page = client.get("/cases")
    assert page.status_code == 200 and "<div id=\"root\">" in page.text
    asset = next((config.ROOT / "web" / "dist" / "assets").iterdir())
    assert client.get(f"/assets/{asset.name}").status_code == 200


@pytest.mark.parametrize("name", ["/../../../../platform/probe", r"\..\..\..\..\platform\probe", "x/../../../../platform/probe"])
def test_the_scenario_lab_reads_only_known_datasets(client, name):
    """The dataset name becomes part of a file name: anything but a known dataset is refused before that."""
    probe = config.DATA / "platform" / "probe.json"
    probe.parent.mkdir(parents=True, exist_ok=True)
    (config.RESULTS / "phase3").mkdir(parents=True, exist_ok=True)
    probe.write_text('{"customers": [], "summary": [], "probe": "OUTSIDE-FILE-READ"}', encoding="utf-8")
    try:
        r = client.get("/api/lab", params={"dataset": name})
        assert r.status_code == 404 and "OUTSIDE-FILE-READ" not in r.text
    finally:
        probe.unlink()
