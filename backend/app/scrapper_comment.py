"""Ambil komentar dari halaman video lalu analisis sentimennya (Playwright)."""

import logging
import random
import time

from .analysis.analysis_comment import analyze_comments_from_data, lexicon

logger = logging.getLogger(__name__)

# Beberapa kandidat selector karena TikTok sering mengubah data-e2e.
COMMENT_SELECTORS = [
    'span[data-e2e="comment-level-1"]',
    'div[data-e2e="comment-level-1"]',
    '[data-e2e="comment-item"]',
    'p[data-e2e="comment-text"]',
    '[data-e2e="comment-list"] > div',
    '[data-e2e="comment-list"] div[class*="comment"]',
]


def random_delay(min_delay=1, max_delay=3):
    time.sleep(random.uniform(min_delay, max_delay))


def wait_for_page_load(driver):
    """Tunggu halaman siap (dom readyState complete) lalu beri jeda singkat."""
    for _ in range(20):
        ready = driver.evaluate("return document.readyState")
        if ready == "complete":
            break
        time.sleep(1)
    time.sleep(2)


def find_comment_selectors(driver):
    """Kembalikan selector komentar pertama yang memuat elemen, atau None."""
    for selector in COMMENT_SELECTORS:
        try:
            count = driver.query_all(selector).count()
        except Exception:
            continue
        if count:
            logger.info("Ditemukan %d elemen dengan selector: %s", count, selector)
            return selector
    return None


def _scroll_comment_container(driver, selector):
    """Scroll kontainer komentar (atau halaman) untuk memuat komentar lain."""
    try:
        return driver.evaluate(
            """
            (selector) => {
                const root = document.querySelector(selector);
                if (!root) { window.scrollTo(0, document.body.scrollHeight); return false; }
                let node = root.parentElement;
                while (node) {
                    const style = window.getComputedStyle(node);
                    const scrollable =
                        style.overflowY === 'auto' || style.overflowY === 'scroll';
                    if (scrollable && node.scrollHeight > node.clientHeight + 10) {
                        node.scrollTop = node.scrollHeight;
                        return true;
                    }
                    node = node.parentElement;
                }
                window.scrollTo(0, document.body.scrollHeight);
                return false;
            }
            """,
            selector,
        )
    except Exception as exc:
        logger.warning("Gagal scroll kontainer komentar: %s", exc)
        return False


def collect_comments(driver, max_scroll=5):
    selector = find_comment_selectors(driver)
    if not selector:
        time.sleep(5)
        selector = find_comment_selectors(driver)
    if not selector:
        logger.info("Selector komentar tidak ditemukan.")
        driver.screenshot("debug_screenshot.png")
        return []

    comments = []
    seen = set()

    for attempt in range(max_scroll + 1):
        elements = driver.query_all(selector).all()
        for element in elements:
            try:
                text = (element.inner_text() or "").strip()
                if text and text not in seen:
                    seen.add(text)
                    comments.append(text)
            except Exception:
                # Elemen bisa jadi stale setelah re-render — lewati saja.
                continue

        logger.info("Scroll komentar %d/%d: %d komentar", attempt + 1, max_scroll + 1, len(comments))
        if attempt == max_scroll:
            break

        _scroll_comment_container(driver, selector)
        random_delay(1, 2)

    logger.info("Total komentar diambil: %d", len(comments))
    return comments


def prepare_comments_view(driver) -> None:
    """Tutup onboarding & buka panel Comments sebelum mengambil komentar.

    TikTok menampilkan overlay "Got it" pada sesi baru dan memilih tab
    "You may like" secara default, sehingga komentar tidak pernah muncul
    bila tidak diklik dulu.
    """
    for text in ("Got it", "Got it!", "Mengerti", "Oke"):
        try:
            driver.click_text(text, timeout=2_000)
            logger.info("Overlay onboarding ditutup: %s", text)
            time.sleep(1)
            break
        except Exception:
            continue

    try:
        driver.click_tab("Comments", timeout=5_000)
        logger.info("Tab Comments dibuka.")
        time.sleep(2)
    except Exception:
        # Fallback: klik teks "Comments" bila bukan elemen role=tab.
        try:
            driver.click_text("Comments", timeout=3_000)
            logger.info("Tab Comments dibuka via teks.")
            time.sleep(2)
        except Exception:
            logger.info("Tab Comments tidak ditemukan (mungkin sudah aktif).")


def cek(driver, video_data):
    try:
        url = video_data["video_link"]
        driver.goto(url)
        random_delay(2, 4)
        logger.info("Mengunjungi URL: %s", url)
        wait_for_page_load(driver)
        prepare_comments_view(driver)

        comments = collect_comments(driver)
        return analyze_comments_from_data(comments, lexicon)
    except Exception as exc:
        logger.warning("Terjadi error saat mengambil komentar: %s", exc)
        driver.screenshot("error_screenshot.png")
        return []
