"""Cookie TikTok tidak lagi disimpan di source code.

Sumber dibaca dengan prioritas:

1. ``TIKTOK_COOKIES_JSON`` — string JSON di environment variable.
2. ``TIKTOK_COOKIES_FILE`` / ``backend/app/cookies.json`` — file lokal yang
   sudah masuk ke ``.gitignore``.
3. Daftar kosong — scraper tetap berjalan tanpa cookie (mode guest).

Format yang diterima:
- array cookie langsung, atau
- hasil ekspor Cookie-Editor / EditThisCookie:
  ``{"url": "https://www.tiktok.com", "cookies": [...]}``

Cookie bersifat sensitif dan session. Perbarui file JSON lokal Anda sendiri
saat kedaluwarsa; jangan pernah meng-commit-nya ke repository.
"""

import json
import logging
import os

from .config import settings

logger = logging.getLogger(__name__)


def _extract_cookies(payload) -> list:
    """Terima array langsung atau objek hasil ekspor ekstensi browser."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("cookies"), list):
        return payload["cookies"]
    return []


def _load_cookies():
    raw_json = settings.TIKTOK_COOKIES_JSON.strip()
    if raw_json:
        try:
            cookies = _extract_cookies(json.loads(raw_json))
            if cookies:
                return cookies
            logger.warning("TIKTOK_COOKIES_JSON tidak mengandung daftar cookie.")
        except json.JSONDecodeError as exc:
            logger.warning("TIKTOK_COOKIES_JSON tidak valid: %s", exc)

    path = settings.cookies_file
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as file:
                cookies = _extract_cookies(json.load(file))
            if cookies:
                return cookies
            logger.warning("Isi %s tidak mengandung daftar cookie.", path)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Gagal memuat cookies dari %s: %s", path, exc)
    else:
        logger.info("File cookies tidak ditemukan di %s. Lanjut tanpa cookie.", path)

    return []


cookie = _load_cookies()
