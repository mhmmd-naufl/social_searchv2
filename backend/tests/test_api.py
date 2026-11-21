"""Tes endpoint API tanpa memanggil Selenium atau MongoDB sungguhan."""

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app import jobs
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_jobs():
    jobs._jobs.clear()
    yield
    jobs._jobs.clear()


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["message"] == "Social Search API"


def test_search_membuat_job_dan_mengembalikan_hasil(monkeypatch):
    monkeypatch.setattr(
        "app.main.find_documents",
        lambda query: [{"video_id": "v1", "keyword": "bwi"}],
    )

    response = client.post("/search", params={"keyword": "bwi"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "accepted"
    assert body["reused"] is False

    assert body["inline"] is True
    assert body["data"][0]["video_id"] == "v1"


def test_search_menggunakan_job_aktif_yang_sama(monkeypatch):
    monkeypatch.setattr("app.main.find_documents", lambda query: [])
    active = jobs.create_job("bwi")

    body = client.post("/search", params={"keyword": "bwi"}).json()
    assert body["job_id"] == active.id
    assert body["reused"] is True
    assert len(jobs._jobs) == 1


def test_status_job_tidak_ditemukan():
    response = client.get("/search/status/tidak-ada")
    assert response.status_code == 404


def test_get_video_mengubah_objectid(monkeypatch):
    monkeypatch.setattr(
        "app.main.find_documents",
        lambda query: [{"_id": ObjectId(), "video_id": "v1", "keyword": "bwi"}],
    )

    response = client.get("/video", params={"video_id": "v1"})
    assert response.status_code == 200
    assert isinstance(response.json()["data"][0]["_id"], str)


def test_insights_mengembalikan_error_saat_key_tidak_diset(monkeypatch):
    monkeypatch.setattr("app.insights.LLM_API_KEY", "")
    monkeypatch.setattr(
        "app.insights.find_documents",
        lambda query: [{"video_id": "v1", "comment_analyzed": [{"text": "halo"}]}],
    )

    response = client.get("/video/v1/insights")
    assert response.status_code == 503
    assert "LLM_API_KEY" in response.json()["detail"]


def test_insights_memakai_cache(monkeypatch):
    monkeypatch.setattr("app.insights.LLM_API_KEY", "test-key")
    cached_payload = {
        "themes": [{"title": "Jalan rusak", "share": 50, "description": "x"}],
        "summary": "Ringkasan singkat.",
        "highlights": ["Kutipan"],
    }

    class FakeCollection:
        def find_one(self, query):
            return {"video_id": "v1", "payload": cached_payload}

    monkeypatch.setattr("app.insights.db", {"insights": FakeCollection()})

    response = client.get("/video/v1/insights")
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "cache"
    assert body["data"]["summary"] == "Ringkasan singkat."


def test_keywords_mengembalikan_keyword_yang_sudah_ada(monkeypatch):
    class FakeCollection:
        def aggregate(self, pipeline):
            return [
                {"_id": "kunjungan wakil presiden", "videos": 12, "comments": 124},
                {"_id": "banyuwangi", "videos": 2, "comments": 0},
            ]

    monkeypatch.setattr("app.main.db", {"videos": FakeCollection()})

    response = client.get("/keywords")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data[0]["keyword"] == "kunjungan wakil presiden"
    assert data[0]["comments"] == 124
