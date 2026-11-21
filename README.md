# Social Search

[![CI](https://github.com/mhmmd-naufl/social_searchv2/actions/workflows/ci.yml/badge.svg)](https://github.com/mhmmd-naufl/social_searchv2/actions/workflows/ci.yml)

Analisis sentimen komentar TikTok berbasis leksikon Bahasa Indonesia, dengan
opsi Insight AI untuk merangkum tema secara otomatis.

> Versi awal proyek ini dikembangkan saat **magang semester**. Repositori ini
> adalah hasil penyusunan ulang dan pembaruan lanjutan untuk keperluan
> portofolio — arsitektur, dependensi, UI, dan pengujiannya telah disempurnakan
> dari versi magang tersebut.

---

## Ringkasan

Cari kata kunci → kumpulkan video & komentar → lihat ringkasan sentimen
(positif / negatif / netral) → buka detail untuk membaca komentar dan analisis
tematis. Semua hasil disimpan di MongoDB sehingga pencarian ulang langsung
menggunakan cache.

Alternatif tanpa scraping: unggah CSV/JSON atau tempel komentar langsung pada
halaman `/upload`.

## Fitur

- Scraping TikTok dengan Playwright (selector cadangan, scroll otomatis,
  penanganan overlay & tab komentar).
- Analisis sentimen leksikon: normalisasi slang, negasi, frasa multi-kata, emoji.
- Insight AI (Groq / OpenRouter) untuk tema, ringkasan, dan kutipan — di-cache
  di MongoDB.
- Job background: `BackgroundTasks` untuk lokal, Redis + Celery worker terpisah
  untuk produksi. Dedup job per kata kunci.
- UI responsif: ringkasan global, filter & urutan, pagination komentar, panel
  progres dengan minigame saat menunggu scraping.
- REST API dengan dokumentasi Swagger di `/docs`, test otomatis, dan CI.

## Teknologi

| Layer | Stack |
|---|---|
| Frontend | React 19, Vite 6, React Router 7, Chart.js |
| Backend | FastAPI, Playwright, PyMongo, Celery |
| Data | MongoDB, Redis (broker & state job) |
| Konfigurasi | pydantic-settings |
| Analisis | NLTK, Sastrawi, leksikon sendiri, Groq / OpenRouter |
| Kualitas | pytest, Ruff, ESLint, GitHub Actions |
| Deploy | Docker Compose, Fly.io, Vercel, MongoDB Atlas |

## Alur singkat

```
Browser → API FastAPI ─┬─ cache MongoDB ─────────────→ hasil
                       └─ job → Worker (Playwright) → TikTok
                                      ↓
                          MongoDB ← upsert video & komentar
                                      ↓
                          Insight AI (Groq) → cache
```

## Menjalankan

### Docker Compose

```bash
copy backend\.env.example backend\.env
copy frontend\.env.example frontend\.env
docker compose up --build
```

Frontend `http://localhost:5173` · API `http://localhost:8000/docs`.

### Lokal

```bash
# backend
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
playwright install chromium
python -m nltk.downloader stopwords
copy .env.example .env
python seed_demo.py
uvicorn app.main:app --reload --port 8000

# frontend (terminal lain)
cd frontend
npm install
npm run dev
```

Jika port `8000` bentrok dengan aplikasi lain, jalankan backend dengan
`--port 8002` dan set `VITE_API_URL=http://localhost:8002` di `frontend/.env`.

## Endpoint utama

| Method | Endpoint | Fungsi |
|---|---|---|
| `GET` | `/` | Health check |
| `GET` | `/keywords` | Kata kunci yang sudah punya data (tanpa scraping) |
| `POST` | `/search?keyword=...` | Mulai job / ambil hasil cache |
| `GET` | `/search/status/{job_id}` | Status job |
| `GET` | `/video?video_id=...` | Detail video |
| `GET` | `/video/{video_id}/insights` | Insight AI |
| `POST` | `/analyze/upload` | Analisis komentar dari CSV/JSON |
| `GET` | `/analyze/{upload_id}` | Ambil ulang hasil upload |
| `GET` | `/docs` | Swagger UI |

## Pengujian

```bash
cd backend
pytest
ruff check app tests

cd ../frontend
npm run lint
npm run build
```

## Konfigurasi

| Variable | Default | Keterangan |
|---|---|---|
| `MONGO_URI` | `mongodb://localhost:27017` | Koneksi MongoDB |
| `CORS_ORIGINS` | `localhost` + `127.0.0.1` | Origin yang diizinkan |
| `TIKTOK_COOKIES_JSON` / `_FILE` | kosong | Cookie TikTok (opsional) |
| `HEADLESS` | `1` | `0` untuk menampilkan browser saat scraping |
| `LLM_PROVIDER` / `LLM_API_KEY` | `groq` / kosong | Insight AI |
| `CELERY_BROKER_URL` | kosong | Isi `redis://...` untuk mode worker |
| `VITE_API_URL` | `http://localhost:8000` | Base URL API di frontend |

## Catatan

- Cookie TikTok bersifat sensitif dan mudah kedaluwarsa; file `cookies.json`
  masuk `.gitignore`. Jangan pernah meng-commit kredensial.
- Scraping bergantung pada struktur halaman TikTok dan dapat terkena captcha.
  Halaman `/upload` tersedia sebagai alternatif yang stabil dan legal.
- Data contoh di `backend/demo/sample_videos.json` bisa dimuat dengan
  `python seed_demo.py` agar UI langsung terisi tanpa scraping.

Lihat juga: [panduan deploy](DEPLOYMENT.md) dan
[catatan data scraping](DATA_NOTICE.md).
