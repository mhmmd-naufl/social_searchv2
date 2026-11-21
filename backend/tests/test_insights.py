"""Regression test untuk prompt LLM yang memuat contoh JSON."""

import json

import httpx

from app import insights


def test_call_llm_prompt_aman_dan_valid(monkeypatch):
    payload = {
        "themes": [{"title": "Tema", "share": 100, "description": "Deskripsi."}],
        "summary": "Ringkasan.",
        "highlights": ["Kutipan"],
    }
    captured = {}

    class FakeResponse:
        status_code = 200
        text = ""

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(payload)}}]}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured["content"] = json["messages"][0]["content"]
        return FakeResponse()

    monkeypatch.setattr(httpx, "post", fake_post)

    result = insights._call_llm("groq", ["komentar satu", "komentar dua"])

    # Bug lama: str.format() mengira "{...}" di contoh JSON sebagai placeholder.
    assert "komentar satu" in captured["content"]
    assert "komentar dua" in captured["content"]
    assert result["summary"] == "Ringkasan."
    assert result["themes"][0]["title"] == "Tema"
