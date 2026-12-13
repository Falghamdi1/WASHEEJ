"""Stage 3 slice e: the API answers and the route table stay exactly as recorded while the API is reorganised.
SYNTHETIC DATA.

The answer reference (fixtures/s3e_api_snapshot.json) was taken from the code before any slice e change (commit
5d1bdcb); the route reference (fixtures/s3e_routes.json) after pagination and filters were added, before the split.
A difference fails the test and writes the differing answers to a temporary folder for a diff.
"""
import json
from pathlib import Path

import pytest

from tests.ops_fixtures import needs_data

pytest.importorskip("sqlalchemy")

ROUTES = Path(__file__).parent / "fixtures" / "s3e_routes.json"


@needs_data
def test_api_answers_match_the_reference(tmp_path):
    from tests import api_snapshot as A
    reference = json.loads(A.FIXTURE.read_text(encoding="utf-8"))
    diff = A.compare(reference, A.capture(), tmp_path / "diff")
    assert diff == [], f"answers changed: {diff} (bodies in {tmp_path / 'diff'})"


def route_table() -> dict:
    from washeej.api import server
    from washeej.ops import web
    if not getattr(server.app.state, "ops_routes", False):          # the same full table whichever test ran first
        server.app.include_router(web.router)
        server.app.state.ops_routes = True
        server.app.router.routes.sort(key=lambda r: getattr(r, "path", "") == "/{path:path}")
    routes = []
    for r in server.app.router.routes:
        if hasattr(r, "effective_route_contexts"):              # FastAPI 0.165 keeps an included router as one entry
            routes += [[c.path, sorted(c.original_route.methods or []), c.endpoint.__name__] for c in r.effective_route_contexts()]
        else:
            routes.append([r.path, sorted(getattr(r, "methods", None) or []), getattr(getattr(r, "endpoint", None), "__name__", type(r).__name__)])
    server.app.openapi_schema = None
    return dict(routes=sorted(routes), last=routes[-1][0], openapi_paths=server.app.openapi()["paths"])


def test_route_table_matches_the_reference():
    table = route_table()
    assert table["last"] == "/{path:path}" or not (Path(__file__).parents[1] / "web" / "dist").exists()
    assert table == json.loads(ROUTES.read_text(encoding="utf-8"))


if __name__ == "__main__":        # python -m tests.test_s3_api_snapshot  (re)takes the route reference
    ROUTES.write_text(json.dumps(route_table(), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("route reference written")
