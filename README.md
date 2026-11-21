# Social Search

[![CI](https://github.com/mhmmd-naufl/social_searchv2/actions/workflows/ci.yml/badge.svg)](https://github.com/mhmmd-naufl/social_searchv2/actions/workflows/ci.yml)

Aplikasi yang saya bangun untuk mencari konten TikTok lalu membaca sentimen
komentarnya. Versi awalnya saya kerjakan saat **magang semester**; versi di
repositori ini sudah saya susun ulang dan saya perbarui untuk portofolio.

---

## Cerita singkat

Waktu magang saya diberi tugas membuat alat bantu analisis komentar TikTok.
Saya rakit versi pertama dengan Selenium, leksikon bahasa Indonesia buatan
sendiri, dan MongoDB. Setelah magang selesai, saya meninjau ulang kodenya dan
memutuskan banyak hal tidak lagi saya sukai: chromedriver yang harus dipasang
manual, job yang hanya hidup di memori, dan UI yang belum nyaman dipakai.

Jadi saya bangun ulang bagian-bagian itu. Yang Anda lihat di sini adalah hasil
penyempurnaan tersebut — bukan versi magang yang dibiarkan apa adanya.

## Yang saya kerjakan

**Dulu (versi magang):**

- Scraping dengan Selenium + chromedriver manual.
- Analisis sentimen berbasis leksikon dan Sastrawi.
- Job scraping berjalan di memori proses.
- Tampilan hasil per video, tanpa ringkasan keseluruhan.

**Sekarang (versi portofolio):**

- Saya ganti Selenium dengan **Playwright** — browser dan driver diunduh
  otomatis, tidak ada lagi path chromedriver yang saya set manual.
- Saya tambahkan **Redis + Celery** sebagai worker terpisah, supaya scraping
  tidak mengganggu API dan state job tidak hilang saat proses restart.
- Saya pindahkan konfigurasi ke **pydantic-settings** agar enverna tervalidasi.
- Saya tambahkan **halaman `/upload`** — pengguna bisa menganalisis komentar
  dari CSV/JSON tanpa login TikTok sama sekali. Ini saya masukkan karena
  scraping bukan satu-satunya jalan, dan sering kena captcha.
- Saya tambahkan **Insight AI** (Groq/OpenRouter) untuk merangkum tema komentar,
  dengan cache di MongoDB agar tidak memanggil LLM berkali-kali.
- Saya rapikan UI: ringkasan global, urutan hasil, pagination komentar, panel
  progres dengan minigame saat menunggu scraping, dan tampilan mobile.
- Saya perbaiki leksikon untuk slang dan emoji yang sering saya temukan di
  komentar nyata (`thebest`, `mntp`, `👍`, `👎`, dan lain-lain).
- Saya lengkapi test, Ruff, ESLint, dan CI.

## Keputusan yang saya ambil

- **Playwright, bukan Selenium.** Alasan praktisnya: saya tidak ingin pengguna
  repot memasang driver. Playwright juga lebih stabil untuk selector TikTok
  yang sering berubah.
- **Worker terpisah.** Saya sengaja memisahkan scraping dari API. Ketika TikTok
  memblokir atau cookie kedaluwarsa, yang terdampak hanya worker, bukan web app.
- **Upload sebagai fallback.** Saya tidak ingin aplikasi ini bergantung penuh
  pada cookie. Jadi saya sediakan jalur analisis yang sepenuhnya legal dan
  selalu bisa dipakai.
- **Leksikon tetap utama, LLM sebagai pelengkap.** Saya mempertahankan analisis
  leksikon karena cepat dan gratis; LLM saya pakai hanya untuk insight tematis.

## Stack yang saya pakai

| Layer | Teknologi |
|---|---|
| Frontend | React 19, Vite 6, React Router 7, Chart.js |
| Backend | FastAPI, Playwright, PyMongo, Celery |
| Data | MongoDB, Redis |
| Konfigurasi | pydantic-settings |
| Analisis | NLTK, Sastrawi, leksikon sendiri, Groq / OpenRouter |
| Kualitas | pytest, Ruff, ESLint, GitHub Actions |
| Deploy | Docker Compose, Fly.io, Vercel, MongoDB Atlas |

## Cara saya jalankan

```bash
# Docker Compose
copy backend\.env.example backend\.env
copy frontend\.env.example frontend\.env
docker compose up --build
```

Atau lokal:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
playwright install chromium
python -m nltk.downloader stopwords
copy .env.example .env
python seed_demo.py
uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

Frontend di `http://localhost:5173`, API di `http://localhost:8000/docs`.
Kalau port 8000 dipakai aplikasi lain, saya jalankan backend dengan
`--port 8002` dan mengubah `VITE_API_URL` di `frontend/.env`.

## Endpoint yang saya sediakan

| Method | Endpoint | Fungsi |
|---|---|---|
| `GET` | `/` | Health check |
| `GET` | `/keywords` | Kata kunci yang sudah punya data, tanpa scraping |
| `POST` | `/search?keyword=...` | Mulai job atau ambil hasil cache |
| `GET` | `/search/status/{job_id}` | Status job |
| `GET` | `/video?video_id=...` | Detail video |
| `GET` | `/video/{video_id}/insights` | Insight AI |
| `POST` | `/analyze/upload` | Analisis komentar dari CSV/JSON |
| `GET` | `/analyze/{upload_id}` | Ambil ulang hasil upload |
| `GET` | `/docs` | Swagger UI |

## Test yang saya jalankan

```bash
cd backend
pytest
ruff check app tests

cd ../frontend
npm run lint
npm run build
```

## Hal yang masih saya perhatikan

- Cookie TikTok sensitif dan cepat kedaluwarsa. Saya simpan di
  `backend/app/cookies.json` yang sudah saya masukkan ke `.gitignore`.
- Scraping bergantung pada struktur halaman TikTok dan kadang terkena captcha.
  Untuk demo, saya lebih sering pakai data contoh dari `python seed_demo.py`
  atau halaman `/upload`.
- Mode headless (`HEADLESS=1`) saya jadikan default agar browser tidak muncul;
  kalau mulai sering diblokir, saya tinggal balik ke `0` saat develop.

Dokumentasi lain yang saya tulis: [panduan deploy](DEPLOYMENT.md) dan
[catatan data scraping](DATA_NOTICE.md).
