"""Penyimpanan state job scraping.

Default: in-memory (cocok untuk develop & test, tanpa service tambahan).
Jika ``CELERY_BROKER_URL`` diisi, state juga ditulis ke Redis (write-through)
sehingga job tetap terbaca oleh worker di proses/machine lain.

API publik (create_job, get_job, get_active_job, set_running, set_done,
set_failed, ``_jobs``) sengaja dipertahankan agar kode lama & test tidak berubah.
"""

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from uuid import uuid4

from .config import settings

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_jobs: Dict[str, "Job"] = {}
_MAX_JOBS = 50
_JOB_TTL_SECONDS = 24 * 60 * 60

_redis_client = None
_redis_ready = False


def _get_redis():
    """Redis client lazily dibuat hanya kalau CELERY_BROKER_URL diisi."""
    global _redis_client, _redis_ready
    if _redis_ready:
        return _redis_client
    _redis_ready = True

    url = settings.CELERY_BROKER_URL.strip()
    if not url:
        return None
    try:
        import redis

        _redis_client = redis.from_url(url, decode_responses=True)
        _redis_client.ping()
        logger.info("Redis job store aktif: %s", url)
    except Exception as exc:  # pragma: no cover - tergantung lingkungan
        logger.warning("Redis tidak tersedia (%s). Job store tetap in-memory.", exc)
        _redis_client = None
    return _redis_client


def _redis_key(job_id: str) -> str:
    return f"job:{job_id}"


@dataclass
class Job:
    id: str
    keyword: str
    status: str = "pending"  # pending | running | done | failed
    source: str = ""
    keyword_found: bool = True
    data: List[dict] = field(default_factory=list)
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)

    def to_dict(self):
        return {
            "job_id": self.id,
            "keyword": self.keyword,
            "status": self.status,
            "source": self.source,
            "keyword_found": self.keyword_found,
            "data": self.data,
            "error": self.error,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, payload: dict) -> "Job":
        return cls(
            id=payload["job_id"],
            keyword=payload["keyword"],
            status=payload.get("status", "pending"),
            source=payload.get("source", ""),
            keyword_found=payload.get("keyword_found", True),
            data=payload.get("data", []),
            error=payload.get("error"),
            created_at=payload.get("created_at", time.time()),
        )


def _persist(job: "Job") -> None:
    """Tulis state job ke Redis (bila aktif). Dipanggil di dalam _lock."""
    client = _get_redis()
    if client is None:
        return
    try:
        payload = job.to_dict()
        payload["created_at"] = job.created_at
        client.setex(_redis_key(job.id), _JOB_TTL_SECONDS, json.dumps(payload, ensure_ascii=False))
    except Exception as exc:  # pragma: no cover
        logger.warning("Gagal menyimpan job %s ke Redis: %s", job.id, exc)


def _prune_locked():
    """Batasi jumlah job in-memory agar memori tidak tumbuh terus."""
    if len(_jobs) <= _MAX_JOBS:
        return
    oldest = sorted(_jobs.values(), key=lambda job: job.created_at)[:-_MAX_JOBS]
    for job in oldest:
        _jobs.pop(job.id, None)


def create_job(keyword: str) -> Job:
    job = Job(id=uuid4().hex, keyword=keyword)
    with _lock:
        _jobs[job.id] = job
        _prune_locked()
        _persist(job)
    return job


def _get_job_locked(job_id: str) -> Optional[Job]:
    """Ambil job dari memory; jika tidak ada, pulihkan dari Redis.

    Dipanggil di dalam ``_lock``. Penting untuk worker Celery yang berjalan
    di proses terpisah: state job hanya ada di Redis, bukan di memory API.
    """
    job = _jobs.get(job_id)
    if job is not None:
        return job

    client = _get_redis()
    if client is None:
        return None
    try:
        raw = client.get(_redis_key(job_id))
    except Exception as exc:  # pragma: no cover
        logger.warning("Gagal membaca job %s dari Redis: %s", job_id, exc)
        return None
    if not raw:
        return None

    try:
        restored = Job.from_dict(json.loads(raw))
    except (ValueError, KeyError, TypeError) as exc:
        logger.warning("Data job %s di Redis rusak: %s", job_id, exc)
        return None
    _jobs[restored.id] = restored
    return restored


def get_job(job_id: str) -> Optional[Job]:
    with _lock:
        return _get_job_locked(job_id)


def get_active_job(keyword: str) -> Optional[Job]:
    """Cari job pending/running untuk keyword yang sama (anti-duplikat)."""
    with _lock:
        for job in _jobs.values():
            if job.keyword == keyword and job.status in {"pending", "running"}:
                return job

    client = _get_redis()
    if client is None:
        return None
    try:
        for key in client.scan_iter(match="job:*", count=100):
            raw = client.get(key)
            if not raw:
                continue
            payload = json.loads(raw)
            if payload.get("keyword") == keyword and payload.get("status") in {
                "pending",
                "running",
            }:
                return Job.from_dict(payload)
    except Exception as exc:  # pragma: no cover
        logger.warning("Gagal memindai job aktif di Redis: %s", exc)
    return None


def set_running(job_id: str) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if job is not None:
            job.status = "running"
            _persist(job)


def set_done(job_id: str, data: list, source: str = "", keyword_found: bool = True) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if job is not None:
            job.status = "done"
            job.data = data
            job.source = source
            job.keyword_found = keyword_found
            _persist(job)


def set_failed(job_id: str, error: str) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if job is not None:
            job.status = "failed"
            job.error = error
            _persist(job)
