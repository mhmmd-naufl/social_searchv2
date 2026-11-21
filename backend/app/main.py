"""API FastAPI untuk Social Search."""

import json
import logging
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import jobs
from .config import CORS_ORIGINS, settings
from .database import db, ensure_indexes, find_documents
from .insights import get_insights
from .scrapper import search_video
from .serializers import fix_objectid
from .tasks import run_scrape_job

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_indexes()
    yield


app = FastAPI(lifespan=lifespan)

# Origin dibatasi, bukan "*". Sesuaikan CORS_ORIGINS di backend/.env.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)




@app.get("/")
def read_root():
    return {"message": "Social Search API"}


@app.post("/search")
def start_search(
    background_tasks: BackgroundTasks,
    keyword: str = Query(..., min_length=1),
):
    """Kembalikan data langsung bila tersedia, jika tidak mulai job scraping."""
    keyword = keyword.strip()
    if not keyword:
        raise HTTPException(status_code=400, detail="Keyword is required")

    # Data dari DB/fallback langsung dikembalikan agar tidak bergantung
    # pada job in-memory saat ada beberapa machine.
    cached = find_documents({"keyword": keyword})
    if cached:
        return {
            "status": "accepted",
            "job_id": "inline",
            "reused": False,
            "inline": True,
            "source": "cache",
            "keyword_found": any(item.get("keyword") == keyword for item in cached),
            "data": fix_objectid(cached),
        }

    # Hindari beberapa scraping bersamaan untuk keyword yang sama.
    active = jobs.get_active_job(keyword)
    if active is not None:
        return {"status": "accepted", "job_id": active.id, "reused": True}

    job = jobs.create_job(keyword)

    if settings.celery_enabled:
        # Produksi: kirim ke worker yang berjalan di proses terpisah.
        from .celery_app import scrape_task

        scrape_task.delay(job.id, keyword)
    else:
        # Development: jalankan di thread BackgroundTasks (tanpa Redis).
        background_tasks.add_task(run_scrape_job, job.id, keyword)

    return {"status": "accepted", "job_id": job.id, "reused": False}


@app.get("/search/status/{job_id}")
def search_status(job_id: str):
    """Frontend melakukan polling ke endpoint ini sampai status done/failed."""
    job = jobs.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan")
    return job.to_dict()


@app.get("/search")
def search(keyword: str = Query(..., min_length=1)):
    """Endpoint lama (blocking) — dipertahankan untuk kompatibilitas."""
    keyword = keyword.strip()
    if not keyword:
        raise HTTPException(status_code=400, detail="Keyword is required")

    try:
        cached = find_documents({"keyword": keyword})
        if cached:
            return {"status": "success", "data": fix_objectid(cached), "source": "cache"}

        result = search_video(keyword)
        if not result:
            raise HTTPException(status_code=404, detail="No data found")

        return {"status": "success", "data": fix_objectid(result), "source": "scraper"}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Search gagal untuk keyword %r", keyword)
        raise HTTPException(status_code=500, detail="Scrapper failed") from exc


@app.get("/video")
def get_video(video_id: str = Query(...)):
    data = find_documents({"video_id": video_id})
    return {"status": "success", "data": fix_objectid(data)}


@app.get("/video/{video_id}/insights")
def get_video_insights(video_id: str):
    """Insight AI (tema + ringkasan + kutipan) untuk satu video.

    Di-cache di MongoDB setelah digenerate pertama kali.
    """
    try:
        return get_insights(video_id)
    except RuntimeError as exc:
        message = str(exc)
        if "LLM_API_KEY" in message:
            raise HTTPException(status_code=503, detail=message)
        if "tidak ditemukan" in message:
            raise HTTPException(status_code=404, detail=message)
        raise HTTPException(status_code=502, detail="Gagal memuat insight.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Respons LLM tidak valid.") from exc
    except Exception as exc:  # noqa: BLE001 - balas error generik
        logger.exception("Insight gagal untuk video %s", video_id)
        raise HTTPException(status_code=502, detail="Gagal memuat insight.") from exc


@app.post("/analyze/upload")
async def analyze_upload_endpoint(
    file: UploadFile = File(...),
    source_name: str = Form(""),
):
    """Analisis sentimen komentar dari file CSV/JSON (tanpa scraping).

    Alternatif legal & stabil bila scraping TikTok tidak memungkinkan.
    Kolom teks yang dikenali: text, comment, komentar, isi, content, caption.
    """
    from .upload import analyze_upload

    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File terlalu besar (maks 5 MB).")
    try:
        result = analyze_upload(file.filename or "comments.csv", content, source_name)
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "success", "data": result}


@app.get("/analyze/{upload_id}")
def get_upload_result(upload_id: str):
    """Ambil kembali hasil analisis upload yang sudah tersimpan."""
    from .upload import get_upload

    data = get_upload(upload_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Hasil upload tidak ditemukan.")
    return {"status": "success", "data": data}


@app.get("/keywords")
def list_keywords():
    """Daftar keyword yang sudah punya data di database (untuk testing cepat).

    Diurutkan berdasarkan jumlah komentar, jadi keyword dengan hasil paling
    lengkap muncul lebih dulu. Tidak memicu scraping sama sekali.
    """
    try:
        pipeline = [
            {
                "$group": {
                    "_id": "$keyword",
                    "videos": {"$sum": 1},
                    "comments": {
                        "$sum": {"$size": {"$ifNull": ["$comment_analyzed", []]}}
                    },
                }
            },
            {"$match": {"_id": {"$nin": [None, ""]}}},
            {"$sort": {"comments": -1, "videos": -1}},
            {"$limit": 8},
        ]
        rows = list(db[settings.COLLECTION_NAME].aggregate(pipeline))
    except Exception as exc:  # pragma: no cover - tergantung lingkungan
        logger.exception("Gagal mengambil daftar keyword: %s", exc)
        return {"status": "success", "data": []}

    return {
        "status": "success",
        "data": [
            {
                "keyword": row["_id"],
                "videos": row.get("videos", 0),
                "comments": row.get("comments", 0),
            }
            for row in rows
        ],
    }
