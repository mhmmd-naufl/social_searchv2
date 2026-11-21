"""Injeksi cookie ke Playwright browser.

Menggantikan versi Selenium ``add_cookies_to_driver``. Cookie tetap dibaca
dari env/file (lihat ``cookies.py``) dan di-normalisasi ke format Playwright
di ``playwright_driver._cookie_to_playwright``.
"""

import logging

from .playwright_driver import ScraperBrowser

logger = logging.getLogger(__name__)


def add_cookies_to_browser(browser: ScraperBrowser, cookies_str) -> None:
    """Tambahkan daftar cookie ke browser lalu muat ulang halaman.

    ``cookies_str`` adalah list dict (format export cookie Chrome/JSON).
    Kosong → lanjut tanpa cookie (mode guest).
    """
    if not cookies_str:
        logger.info("Peringatan: `cookies_str` kosong. Melanjutkan tanpa menambahkan cookies.")
        return
    try:
        browser.add_cookies(cookies_str)
    except Exception as exc:
        logger.warning("Peringatan: Gagal menambahkan cookies. Error: %s", exc)
