"""Inisialisasi Playwright browser untuk scraping.

Menggantikan setup Selenium/chromedriver: Playwright mengelola browser &
driver-nya sendiri (diunduh otomatis saat ``playwright install``), jadi
tidak perlu lagi memasang chromedriver manual.

Semua path bisa ditimpa lewat environment variable agar tetap fleksibel
untuk Linux/container maupun Windows.
"""

import logging

from playwright.sync_api import Browser, BrowserContext, sync_playwright

from .config import settings

logger = logging.getLogger(__name__)


def _cookie_to_playwright(cookie: dict) -> dict | None:
    """Ubah satu cookie (format export Chrome/JSON) ke format Playwright.

    Return None bila tidak ada field penting (name/value) — skip, jangan
    gagalkan seluruh batch.
    """
    name = cookie.get("name")
    value = cookie.get("value")
    if name is None or value is None:
        return None

    result: dict = {"name": str(name), "value": str(value)}

    domain = cookie.get("domain")
    if domain:
        result["domain"] = str(domain)
    result["path"] = str(cookie.get("path") or "/")

    # expirationDate (format Chrome) → expiry (epoch detik).
    expiry = cookie.get("expiry") or cookie.get("expirationDate")
    if expiry is not None:
        try:
            result["expires"] = int(float(expiry))
        except (TypeError, ValueError):
            logger.warning("Cookie %s memiliki expiry tidak valid, diabaikan.", name)

    result["secure"] = bool(cookie.get("secure", False))
    result["httpOnly"] = bool(cookie.get("httpOnly", False))

    # Ekspor Chrome memakai: unspecified | lax | strict | no_restriction.
    # Playwright hanya menerima: Lax | Strict | None.
    samesite_map = {
        "unspecified": "Lax",
        "lax": "Lax",
        "strict": "Strict",
        "no_restriction": "None",
        "none": "None",
    }
    raw_samesite = str(cookie.get("sameSite") or "unspecified").lower()
    result["sameSite"] = samesite_map.get(raw_samesite, "Lax")
    # Chromium menolak sameSite=None zonder Secure.
    if result["sameSite"] == "None":
        result["secure"] = True
    return result


class ScraperBrowser:
    """Wraper browser + context Playwright dengan cookie TikTok.

    Dipakai sebagai pengganti ``driver`` lama di module scraper:
    - ``goto(url)``            → buka halaman
    - ``query_all(selector)``  → daftar elemen
    - ``evaluate(script)``     → eksekusi JS di halaman
    - ``add_cookies(list)``    → injeck cookie (format list dict)
    - ``close()``             → tutup semua resource
    """

    def __init__(self) -> None:
        # sync_playwright() adalah context manager; .start() mengembalikan
        # objek Playwright yang dipakai untuk mengakses .chromium.
        self._pw = sync_playwright().start()
        self._browser: Browser = self._pw.chromium.launch(
            headless=settings.HEADLESS,
            args=[
                "--disable-gpu",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--enable-unsafe-swiftshader",
            ],
        )
        self._context: BrowserContext = self._browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        self._page = self._context.new_page()
        self._page.set_default_timeout(60_000)

    # ---------- API mirip driver lama ----------

    def goto(self, url: str) -> None:
        self._page.goto(url)

    def add_cookies(self, cookies) -> None:
        """Injeksi daftar cookie (format list dict dari cookies.json/env)."""
        if not cookies:
            logger.info("Tidak ada cookie untuk ditambahkan (mode guest).")
            return
        # Playwright butuh context di domain yang mau di-set.
        self._page.goto("https://www.tiktok.com/", wait_until="domcontentloaded")
        normalized = [c for c in (_cookie_to_playwright(c) for c in cookies) if c]
        if normalized:
            self._context.add_cookies(normalized)
            logger.info("Cookies berhasil ditambahkan (%d entri).", len(normalized))
        self._page.reload(wait_until="domcontentloaded")

    def query_all(self, css: str):
        """Kembalikan daftar elemen untuk CSS selector (Playwright Locator)."""
        return self._page.locator(css)

    def click(self, css: str, timeout: int = 10_000) -> None:
        """Klik elemen pertama yang cocok dengan selector CSS."""
        self._page.locator(css).first.click(timeout=timeout)

    def click_text(self, text: str, timeout: int = 10_000) -> None:
        """Klik elemen pertama dengan teks persis (mis. tombol 'Got it')."""
        self._page.get_by_text(text, exact=True).first.click(timeout=timeout)

    def click_tab(self, name: str, timeout: int = 10_000) -> None:
        """Klik tab berdasarkan role/name (mis. tab 'Comments')."""
        self._page.get_by_role("tab", name=name).first.click(timeout=timeout)

    def evaluate(self, script: str, *args) -> object:
        """Jalankan JS. ``return ...`` dibungkus arrow function agar valid."""
        expression = script.strip()
        if expression.startswith("return "):
            expression = "() => {" + expression + "}"
        return self._page.evaluate(expression, args)

    def screenshot(self, path: str) -> None:
        self._page.screenshot(path=path, full_page=False)

    def close(self) -> None:
        try:
            self._context.close()
            self._browser.close()
        finally:
            self._pw.stop()
            self._pw = None

    @property
    def context(self) -> BrowserContext:
        return self._context


def setup_selenium_driver() -> ScraperBrowser:
    """Factory pengganti ``selenium_driver.setup_selenium_driver()``.

    Nama dipertahankan agar import lama tetap berfungsi tanpa refactor besar.
    """
    return ScraperBrowser()
