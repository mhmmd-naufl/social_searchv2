"""Analisis insight AI untuk komentar video (tema + ringkasan + kutipan)."""

import json
import logging

from .config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER
from .database import db, find_documents

logger = logging.getLogger(__name__)

# Model default per provider. Bisa di-override via env LLM_MODEL.
DEFAULT_MODELS = {
    # Model lama llama-3.3-70b-versatile sudah di-retire Groq (2026).
    # qwen3.8 multilingual & kuat untuk Bahasa Indonesia, mendukung json_object.
    "groq": "qwen/qwen3.8-27b",
    "openrouter": "openai/gpt-4o-mini",
}

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

PROMPT = """Kamu adalah analis media sosial Indonesia.
Kamu akan diberi daftar komentar TikTok.
Hasilkan JSON persis dengan skema:
{
  "themes": [
    {"title": "<tema singkat 1-4 kata>", "share": <persentase 0-100, integer>,
     "description": "<1-2 kalimat deskripsi dalam bahasa Indonesia>"},
    ...
  ],
  "summary": "<ringkasan 3-5 kalimat dalam bahasa Indonesia>",
  "highlights": ["<1-3 kutipan komentar paling menonjol, kata per kata>"]
}
Aturan:
- "themes" maksimal 5 tema, total "share" harus 100.
- Gunakan bahasa Indonesia yang sederhana.
- Jangan menambahkan field lain.
- Respons harus hanya JSON valid, tanpa teks tambahan, tanpa markdown fence.

Komentar:
<<<COMMENTS>>>
"""


def _base_url(provider: str) -> str:
    provider = provider.lower()
    if provider == "groq":
        return GROQ_API_URL
    if provider == "openrouter":
        return OPENROUTER_API_URL
    raise ValueError(f"Provider LLM tidak dikenal: {provider}")


def _headers(provider: str) -> dict:
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LLM_API_KEY}",
    }
    if provider.lower() == "openrouter":
        headers["HTTP-Referer"] = "https://github.com/mhmmd-naufl/social_searchv2"
        headers["X-Title"] = "Social Search"
    return headers


def _model(provider: str) -> str:
    if LLM_MODEL:
        return LLM_MODEL
    return DEFAULT_MODELS.get(provider.lower(), DEFAULT_MODELS["openrouter"])


def _extract_json(raw: str) -> dict:
    """Pisahkan JSON dari respons LLM (kadang dibungkus markdown fence)."""
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        # Hapus label bahasa di baris pertama (mis. "json")
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw
    # Ambil dari '{' pertama sampai '}' terakhir untuk aman.
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Respons LLM tidak mengandung JSON.")
    return json.loads(raw[start : end + 1])


def _validate(payload: dict) -> dict:
    themes = payload.get("themes")
    summary = payload.get("summary", "")
    highlights = payload.get("highlights", [])
    if not isinstance(themes, list) or not themes:
        raise ValueError("Skema respons tidak valid: themes kosong.")
    cleaned = []
    for theme in themes[:5]:
        cleaned.append(
            {
                "title": str(theme.get("title", "")).strip(),
                "share": int(theme.get("share", 0)),
                "description": str(theme.get("description", "")).strip(),
            }
        )
    return {
        "themes": cleaned,
        "summary": str(summary).strip(),
        "highlights": [str(item).strip() for item in highlights[:3]],
    }


def _call_llm(provider: str, comments: list[str]) -> dict:
    """Panggil API LLM (Groq atau OpenRouter) dan kembalikan payload valid."""
    import httpx

    model = _model(provider)
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                # .replace() agar kurung kurawal contoh JSON di PROMPT tidak
                # dianggap placeholder oleh str.format().
                "content": PROMPT.replace("<<<COMMENTS>>>", "\n".join(comments)),
            }
        ],
        "temperature": 0.3,
        "max_tokens": 800,
        "response_format": {"type": "json_object"},
    }

    response = httpx.post(
        _base_url(provider),
        json=payload,
        headers=_headers(provider),
        timeout=60,
    )
    if response.status_code != 200:
        raise RuntimeError(
            f"LLM {provider} gagal (HTTP {response.status_code}): {response.text[:300]}"
        )
    body = response.json()
    raw = body.get("choices", [{}])[0].get("message", {}).get("content", "")
    return _validate(_extract_json(raw))


def get_insights(video_id: str) -> dict:
    """Kembalikan insight video dari cache, atau hit LLM bila belum ada."""
    if not LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY tidak diset di server.")

    # Cache disimpan di collection terpisah agar tidak membebani dokumen utama.
    cache = db["insights"]
    document = cache.find_one({"video_id": video_id})
    if document:
        return {
            "status": "success",
            "source": "cache",
            "data": _validate(document["payload"]),
        }

    # Ambil komentar dari video yang sama.
    videos = find_documents({"video_id": video_id})
    if not videos:
        raise RuntimeError(f"Video {video_id} tidak ditemukan.")
    comments = [
        comment.get("text", "").strip()
        for comment in videos[0].get("comment_analyzed", [])
        if comment.get("text", "").strip()
    ]
    if not comments:
        raise RuntimeError("Video tidak memiliki komentar.")

    payload = _call_llm(LLM_PROVIDER, comments[:40])
    cache.update_one(
        {"video_id": video_id},
        {"$set": {"payload": payload, "provider": LLM_PROVIDER, "model": _model(LLM_PROVIDER)}},
        upsert=True,
    )
    return {"status": "success", "source": "generated", "data": payload}
