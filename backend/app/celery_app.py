"""Celery app & task scraping (dipakai saat CELERY_BROKER_URL diisi).

Worker dijalankan terpisah dari API:

    celery -A app.celery_app.celery worker --loglevel=info

Task melakukan:
1. Cek cache MongoDB → pakai bila ada.
2. Jika tidak ada, jalankan scraper Playwright.
3. Update state job (in-memory + Redis) agar endpoint polling tetap bekerja.
"""

from celery import Celery

from .config import CELERY_BROKER_URL, CELERY_RESULT_BACKEND
from .tasks import run_scrape_job

celery = Celery(
    "social_search",
    broker=CELERY_BROKER_URL or None,
    backend=CELERY_RESULT_BACKEND or None,
)

celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_retry_delay=5,
    task_max_retries=2,
)


@celery.task(bind=True, name="social_search.scrape")
def scrape_task(self, job_id: str, keyword: str) -> dict | None:
    """Jalankan satu job scraping. Dipanggil oleh API via .delay()."""
    return run_scrape_job(job_id, keyword, retry=self.retry)
