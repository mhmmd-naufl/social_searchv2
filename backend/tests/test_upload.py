"""Tes untuk fitur analisis komentar dari file upload."""

import pytest
from fastapi.testclient import TestClient

from app import upload
from app.main import app

client = TestClient(app)


class FakeCollection:
    def __init__(self):
        self.saved = {}

    def update_one(self, query, update, upsert=False):
        self.saved[query["upload_id"]] = update["$set"]

    def find_one(self, query):
        return self.saved.get(query["upload_id"])


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    collection = FakeCollection()
    monkeypatch.setattr(upload, "db", {"uploads": collection})
    return collection


def test_parse_csv_kolom_komentar():
    content = b"komentar;user\nSaya suka sekali, luar biasa!;andin\nTidak bagus;bud\n"
    result = upload.parse_comments_file("komentar.csv", content)
    assert result == ["Saya suka sekali, luar biasa!", "Tidak bagus"]


def test_parse_json_array_string():
    content = b'["mantap sekali", "jelek banget", "biasa saja"]'
    result = upload.parse_comments_file("komen.json", content)
    assert result == ["mantap sekali", "jelek banget", "biasa saja"]


def test_analyze_upload_menyimpan_ringkasan(fake_db):
    response = client.post(
        "/analyze/upload",
        files={"file": ("komen.csv", b"text\nluar biasa mantap\ntidak suka\nbiasa saja\n", "text/csv")},
        data={"source_name": "TikTok"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    data = body["data"]
    assert data["source_name"] == "TikTok"
    assert data["summary"]["total"] == 3
    assert set(data["summary"]["percentages"]) == {"positif", "negatif", "netral"}

    upload_id = data["upload_id"]
    assert upload_id in fake_db.saved

    # Endpoint ambil ulang hasil.
    again = client.get(f"/analyze/{upload_id}")
    assert again.status_code == 200
    assert again.json()["data"]["upload_id"] == upload_id


def test_analyze_upload_file_kosong_ditolak():
    response = client.post(
        "/analyze/upload",
        files={"file": ("kosong.csv", b"text\n", "text/csv")},
    )
    assert response.status_code == 400
