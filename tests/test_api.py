import os
import tempfile

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def test_crud_and_metrics():
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"

        r = client.post("/tasks", json={"title": "écrire le README"})
        assert r.status_code == 201
        tid = r.json()["id"]

        assert client.patch(f"/tasks/{tid}", json={"done": True}).json()["done"] is True
        assert len(client.get("/tasks").json()) == 1

        assert client.post("/tasks", json={"title": ""}).status_code == 422
        assert client.patch("/tasks/999", json={"done": True}).status_code == 404

        metrics = client.get("/metrics").text
        assert "http_requests_total" in metrics
        assert 'tasks_total{done="true"} 1.0' in metrics

        assert client.delete(f"/tasks/{tid}").status_code == 204
        assert client.get("/tasks").json() == []
