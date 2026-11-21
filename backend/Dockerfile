FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    HEADLESS=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
  && python -m nltk.downloader stopwords -q \
  # Playwright mengunduh browser-nya sendiri (tanpa chromedriver manual).
  && python -m playwright install chromium --with-deps

COPY app/ ./app/
COPY demo/ ./demo/

EXPOSE 8000
CMD sh -c "uvicorn app.main:app --host 0.0.0.0 --port $PORT"
