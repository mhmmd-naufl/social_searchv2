"""Scraper halaman pencarian TikTok memakai Playwright.

Alur:
1. Buka URL pencarian.
2. Cari selector hasil yang tersedia (several fallback karena TikTok
   sering mengubah atribut ``data-e2e``).
3. Scroll untuk memuat lebih banyak video.
4. Untuk setiap video, buka detail + ambil komentar (scrapper_comment).
5. Simpan ke MongoDB + file JSON.
"""

import json
import logging
import random
import time
from pathlib import Path
from urllib.parse import quote_plus

from .add_cookie import add_cookies_to_browser
from .cookies import cookie
from .playwright_driver import setup_selenium_driver
from .save import save_to_mongo
from .scrapper_comment import cek

logger = logging.getLogger(__name__)

# TikTok sering mengganti atribut data-e2e. Coba beberapa selector berurutan.
SEARCH_SELECTORS = [
    'div[data-e2e="search_top-item"]',
    'div[data-e2e="search-result-item"]',
    'div[data-e2e="search-card"]',
    'div[data-e2e="search-item"]',
]


def _write_results(final_result: list[dict], filename: str = "final_results.json") -> None:
    Path(filename).write_text(
        json.dumps(final_result, ensure_ascii=False, indent=4),
        encoding="utf-8",
    )


def search_video(keyword: str, max_scroll: int = 3, max_videos: int | None = None) -> list[dict]:
    url = f"https://www.tiktok.com/search?q={quote_plus(keyword)}"
    cookies_str = cookie
    enable_scroll = True
    scroll_delay = 3
    css_selector: str | None = None
    video_details: list[dict] = []
    final_result: list[dict] = []

    driver = None
    try:
        driver = setup_selenium_driver()
        if cookies_str:
            add_cookies_to_browser(driver, cookies_str)
        logger.info("Mengunjungi URL: %s", url)
        driver.goto(url)

        logger.info("Mencari selector hasil pencarian yang tersedia...")
        for selector in SEARCH_SELECTORS:
            try:
                # Playwright Locator: tunggu elemen pertama dengan timeout singkat.
                driver.query_all(selector).first.wait_for(timeout=15_000)
                css_selector = selector
                logger.info("Selector video ditemukan: %s", selector)
                break
            except Exception:
                continue

        if css_selector is None:
            logger.warning("Tidak ada selector yang cocok, pakai selector pertama.")
            css_selector = SEARCH_SELECTORS[0]

        if enable_scroll:
            logger.info("Mode scroll diaktifkan. Melakukan scroll untuk memuat konten...")
            last_height = driver.evaluate("return document.body.scrollHeight")
            for i in range(max_scroll):
                driver.evaluate("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(scroll_delay + random.uniform(0.5, 2.0))

                new_height = driver.evaluate("return document.body.scrollHeight")
                if new_height == last_height:
                    logger.info(
                        "Sudah mencapai bagian bawah halaman setelah %d kali scroll.", i + 1
                    )
                    break
                last_height = new_height
                logger.info("Scroll ke-%d selesai. Tinggi halaman baru: %s px", i + 1, new_height)
            logger.info("Selesai melakukan scroll.")

        elements = driver.query_all(css_selector).all()
        if max_videos is not None:
            elements = elements[:max_videos]
        logger.info("Jumlah video ditemukan: %d", len(elements))

        if elements:
            for i, element in enumerate(elements):
                try:
                    # Playwright Locator memakai .locator(), bukan .query_selector().
                    img_locator = element.locator("img[alt]").first
                    alt_text = img_locator.get_attribute("alt") if img_locator.count() else None
                    desc = alt_text.strip() if alt_text else "(desc tidak ditemukan)"

                    video_link = None
                    author = "(username tidak ditemukan)"
                    video_id = "(video_id tidak ditemukan)"
                    for a_tag in element.locator("a").all():
                        href = a_tag.get_attribute("href")
                        if href and "/video/" in href:
                            video_link = href
                            try:
                                author = href.split("tiktok.com/@")[1].split("/video/")[0]
                            except Exception:
                                author = "(username tidak ditemukan)"
                            video_id = href.rstrip("/").split("/")[-1]
                            break

                    logger.info(
                        "Desc=%s Author=@%s Link=%s ID=%s", desc, author, video_link, video_id
                    )

                    video_details.append(
                        {
                            "desc": desc,
                            "author": author,
                            "video_link": video_link,
                            "video_id": video_id,
                            "keyword": keyword,
                        }
                    )
                except Exception as exc:
                    logger.warning("Error mengambil data video ke-%d: %s", i + 1, exc)
                    continue

        for data in video_details:
            try:
                analyzed_comments = cek(driver, data)
                data["comment_analyzed"] = analyzed_comments
                final_result.append(data)
            except Exception as exc:
                logger.warning(
                    "Gagal scraping komentar untuk video %s: %s", data["video_id"], exc
                )

        _write_results(final_result)
        for data in final_result:
            save_to_mongo(data)

    except Exception as exc:
        logger.exception("Terjadi kesalahan tak terduga: %s", exc)
        if driver is not None:
            try:
                driver.screenshot("error_screenshot_page.png")
                logger.info("Screenshot error disimpan sebagai 'error_screenshot_page.png'.")
            except Exception as screenshot_error:
                logger.warning("Gagal menyimpan screenshot: %s", screenshot_error)

    finally:
        try:
            if driver is not None:
                driver.close()
        except Exception as exc:
            logger.warning("Gagal menutup driver: %s", exc)

    return final_result


if __name__ == "__main__":
    print("Memulai...")
    search_video("banyuwangi")
    print("\nselesai.")
