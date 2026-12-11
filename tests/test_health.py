from fastapi.testclient import TestClient

from clausecheck import __version__
from clausecheck.api.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": __version__,
    }
