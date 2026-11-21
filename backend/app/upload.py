"""Analisis komentar dari file yang di-upload pengguna.

Ini sumber data alternatif yang **tidak memerlukan cookie atau scraping** —
pengguna menempel/mengunggah komentar dari sumber mana pun (TikTok, Instagram,
YouTube, hasil export sendiri). Cocok sebagai fallback legal & stabil.
"""

import csv
import io
import json
import logging
import uuid
from datetime import datetime, timezone

from .analysis.analysis_comment import analyze_comments_from_data, lexicon
from .database import db
from .serializers import fix_objectid

logger = logging.getLogger(__name__)

COLLECTION = "uploads"
TEXT_COLUMNS = ("text", "comment", "komentar", "isi", "content", "caption")


def _detect_delimiter(header: str) -> str:
    for delimiter in (",", ";", "\t", "|"):
        if delimiter in header:
            return delimiter
    return ","


def parse_comments_file(filename: str, content: bytes) -> list[str]:
    """Terima CSV atau JSON, kembalikan daftar teks komentar.

    - CSV: cari kolom bernama text/comment/komentar/isi/content/caption
      (case-insensitive). Jika tidak ada, pakai kolom pertama.
    - JSON: array of string atau array of object dengan kunci di TEXT_COLUMNS.
    """
    name = (filename or "").lower()
    if name.endswith(".json"):
        payload = json.loads(content.decode("utf-8-sig"))
        if isinstance(payload, dict):
            payload = payload.get("comments") or payload.get("data") or []
        if not isinstance(payload, list):
            raise ValueError("JSON harus berupa array komentar.")
        comments = []
        for item in payload:
            if isinstance(item, str):
                text = item
            elif isinstance(item, dict):
                text = next(
                    (item[col] for col in TEXT_COLUMNS if col in item),
                    "",
                )
            else:
                text = ""
            if str(text).strip():
                comments.append(str(text).strip())
        return comments

    # CSV (default)
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text), delimiter=_detect_delimiter(text.splitlines()[0] if text else ""))
    rows = list(reader)
    if not rows:
        return []

    header = [cell.strip().lower() for cell in rows[0]]
    index = next((header.index(col) for col in TEXT_COLUMNS if col in header), None)
    if index is None:
        index = 0  # kolom pertama sebagai fallback

    start = 1 if any(col in header for col in TEXT_COLUMNS) else 0
    comments = []
    for row in rows[start:]:
        if index < len(row) and str(row[index]).strip():
            comments.append(str(row[index]).strip())
    return comments


def summarize(analyzed: list[dict]) -> dict:
    """Ringkasan distribusi sentimen dari hasil analisis."""
    counts = {"positif": 0, "negatif": 0, "netral": 0}
    for item in analyzed:
        label = str(item.get("sentiment", "netral")).lower()
        if label in counts:
            counts[label] += 1
        else:
            counts["netral"] += 1

    total = len(analyzed) or 1
    return {
        "total": len(analyzed),
        "positive": counts["positif"],
        "negative": counts["negatif"],
        "neutral": counts["netral"],
        "percentages": {
            key: round(value / total * 100, 1) for key, value in counts.items()
        },
    }


def analyze_upload(filename: str, content: bytes, source_name: str = "") -> dict:
    """Analisis file upload, simpan hasil ke Mongo, kembalikan dokumen publik."""
    comments = parse_comments_file(filename, content)
    if not comments:
        raise ValueError("Tidak ada komentar yang bisa dibaca dari file.")

    analyzed = analyze_comments_from_data(comments, lexicon)
    document = {
        "upload_id": uuid.uuid4().hex,
        "source_name": source_name or filename,
        "filename": filename,
        "created_at": datetime.now(timezone.utc),
        "summary": summarize(analyzed),
        "comments": analyzed,
    }
    db[COLLECTION].update_one(
        {"upload_id": document["upload_id"]},
        {"$set": document},
        upsert=True,
    )
    return fix_objectid(document)


def get_upload(upload_id: str) -> dict | None:
    document = db[COLLECTION].find_one({"upload_id": upload_id})
    return fix_objectid(document) if document else None
