import io
import pytest
from app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path / "test.db"))
    app.config["TESTING"] = True
    return app.test_client()


def test_home_page(client):
    r = client.get("/")
    assert r.status_code == 200 and b"Student Management Portal" in r.data


def test_valid_usn(client):
    r = client.post("/api/students", json={"usn": "1GM23CS001", "name": "Asha Rao"})
    assert r.status_code == 201


def test_invalid_usn(client):
    r = client.post("/api/students", json={"usn": "BAD123", "name": "X"})
    assert r.status_code == 400


def test_csv_ingestion(client):
    csv_data = b"usn,name,section,semester\n1GM23CS001,Asha Rao,A,4\n1GM23CS002,Ravi K,A,4\nBAD,Nope,A,4\n"
    r = client.post("/api/students/upload", data={"file": (io.BytesIO(csv_data), "r.csv")},
                    content_type="multipart/form-data")
    assert r.get_json()["imported"] == 2 and r.get_json()["rejected"] == ["BAD"]


def test_create_module(client):
    r = client.post("/api/modules", json={"code": "cs401", "title": "DevOps", "credits": 4, "semester": 4})
    assert r.status_code == 201


def test_read_modules(client):
    client.post("/api/modules", json={"code": "CS401", "title": "DevOps"})
    assert [m["code"] for m in client.get("/api/modules").get_json()] == ["CS401"]


def test_update_module(client):
    mid = client.post("/api/modules", json={"code": "CS401", "title": "DevOps"}).get_json()["id"]
    assert client.put(f"/api/modules/{mid}", json={"title": "DevOps Lab"}).status_code == 200
    assert client.get("/api/modules").get_json()[0]["title"] == "DevOps Lab"


def test_delete_module(client):
    mid = client.post("/api/modules", json={"code": "CS401", "title": "DevOps"}).get_json()["id"]
    assert client.delete(f"/api/modules/{mid}").status_code == 200
    assert client.get("/api/modules").get_json() == []


def test_metrics_endpoint(client):
    client.get("/")
    r = client.get("/metrics")
    assert r.status_code == 200 and b"http_requests_total" in r.data
