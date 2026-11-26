# Social Search

[![CI](https://github.com/mhmmd-naufl/social_searchv2/actions/workflows/ci.yml/badge.svg)](https://github.com/mhmmd-naufl/social_searchv2/actions/workflows/ci.yml)

<p align="center">
  <img src="assets/hero.png" alt="Tampilan Social Search: halaman utama, hasil pencarian, detail video, dan upload" width="900">
</p>

Pencarian konten TikTok dengan analisis sentimen komentar berbasis leksikon
Bahasa Indonesia. Versi awal dibangun saat **magang semester 6**, lalu disusun
ulang dan diperbarui sebagai proyek portofolio.

## Tampilan

<table>
  <tr>
    <td width="50%"><img src="assets/home.png" alt="Halaman utama pencarian"></td>
    <td width="50%"><img src="assets/hasil.png" alt="Halaman hasil pencarian dengan ringkasan sentimen"></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/detail.png" alt="Halaman detail video dan analisis komentar"></td>
    <td width="50%"><img src="assets/upload.png" alt="Halaman upload CSV/JSON untuk analisis komentar"></td>
  </tr>
</table>

---

## Awalnya

Aplikasi ini mulanya memakai Selenium, leksikon Sastrawi, dan MongoDB. Job
scraping hidup di memori proses, dan halaman hasil hanya menampilkan satu video
per kartu tanpa ringkasan keseluruhan.

Beberapa waktu kemudian kode ditinjau lagi. Beberapa keputusan lama sudah tidak
nyaman dipertahankan: chromedriver wajib dipasang manual, job hilang saat
proses restart, dan alur pakainya masih kaku. Bagian-bagian itu lalu dibangun
kembali. Versi di repositori ini adalah hasil penyempurnaan itu, bukan versi
magang yang dibiarkan apa adanya.

## Yang berubah

| Dulu | Sekarang |
|---|---|
| Selenium + chromedriver manual | Playwright, browser otomatis |
| Job di memori proses | Redis + Celery, worker terpisah |
| Env dibaca manual | pydantic-settings |
| Scraping saja | Ada halaman `/upload` untuk CSV/JSON |
| Leksikon saja | Leksikon + Insight AI (Groq/OpenRouter), cache MongoDB |
| Kartu per video | Ringkasan global, urutan hasil, pagination komentar, panel progres + minigame |
| Leksikon dasar | Ditambah slang dan emoji dari komentar nyata |
| Test seadanya | pytest, Ruff, ESLint, CI |

## Pertimbangan teknis

- **Playwright menggantikan Selenium.** Path chromedriver tidak perlu disiapkan
  lagi, dan selector TikTok yang sering berubah lebih mudah dijaga.
- **Scraping dipisah dari API.** Saat TikTok memblokir atau cookie kedaluwarsa,
  yang terdampak hanya worker, bukan web app.
- **Jalur upload disediakan.** Scraping tidak selalu bisa diandalkan, jadi
  analisis komentar juga bisa masuk lewat CSV/JSON tanpa login TikTok.
- **Leksikon tetap inti, LLM sebagai pelengkap.** Analisis dasar cepat dan
  gratis. Model bahasa dipakai hanya untuk merangkum tema.

## Stack

| Layer | Teknologi |
|---|---|
| Frontend | React 19, Vite 6, React Router 7, Chart.js |
| Backend | FastAPI, Playwright, PyMongo, Celery |
| Data | MongoDB, Redis |
| Konfigurasi | pydantic-settings |
| Analisis | NLTK, Sastrawi, leksikon sendiri, Groq / OpenRouter |
| Kualitas | pytest, Ruff, ESLint, GitHub Actions |
| Deploy | Docker Compose, Fly.io, Vercel, MongoDB Atlas |

## Menjalankan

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
Jika port 8000 dipakai aplikasi lain, jalankan backend dengan `--port 8002`
dan ubah `VITE_API_URL` di `frontend/.env`.

## Endpoint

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

## Pengujian

```bash
cd backend
pytest
ruff check app tests

cd ../frontend
npm run lint
npm run build
```

## Yang perlu diketahui

- Cookie TikTok sensitif dan cepat kedaluwarsa; disimpan di
  `backend/app/cookies.json` yang sudah masuk `.gitignore`.
- Scraping bergantung pada struktur halaman TikTok dan kadang kena captcha.
  Untuk demo, data contoh bisa dimuat lewat `python seed_demo.py`, atau pakai
  halaman `/upload`.
- `HEADLESS=1` adalah default agar browser tidak muncul. Jika mulai sering
  diblokir, ubah ke `0` saat development.

## Penulis

Muhammad Naufal Aulia ([github.com/mhmmd-naufl](https://github.com/mhmmd-naufl))

Dokumentasi lain: [panduan deploy](DEPLOYMENT.md) dan
[catatan data scraping](DATA_NOTICE.md).
