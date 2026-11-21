"""Logika inti satu job scraping, dipakai baik oleh BackgroundTasks maupun Celery."""

import logging

logger = logging.getLogger(__name__)


def run_scrape_job(job_id: str, keyword: str, retry=None) -> dict | None:
    """Jalankan scraping untuk satu job dan perbarui state-nya.

    Args:
        job_id: ID job dari ``jobs.create_job``.
        keyword: Kata kunci pencarian.
        retry: callback ``self.retry`` milik Celery (opsional). Dipakai agar
               retry mengikuti kebijakan task bila berjalan di worker.

    Returns:
        Ringkasan hasil, atau None bila gagal pada mode fallback (tanpa retry).
    """
    from . import jobs
    from .database import find_documents
    from .scrapper import search_video
    from .serializers import fix_objectid

    jobs.set_running(job_id)
    try:
        cached = find_documents({"keyword": keyword})
        if cached:
            data, source = fix_objectid(cached), "cache"
        else:
            result = search_video(keyword)
            if not result:
                raise RuntimeError("Tidak ada data ditemukan untuk keyword ini.")
            data, source = fix_objectid(result), "scraper"

        keyword_found = any(item.get("keyword") == keyword for item in data)
        jobs.set_done(job_id, data, source, keyword_found=keyword_found)
        return {"job_id": job_id, "status": "done", "count": len(data)}

    except Exception as exc:
        logger.exception("Job %s gagal untuk keyword %r", job_id, keyword)
        jobs.set_failed(job_id, str(exc))
        if retry is not None:
            raise retry(exc=exc, countdown=5)
        return None
