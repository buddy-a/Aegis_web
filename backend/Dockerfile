# Backend image. Build from the backend folder:  docker build -t aegis-api .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN useradd --create-home --uid 10001 aegis

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

USER aegis

EXPOSE 10000

# Apply migrations, then start the API. Secrets come from the environment, never from the image.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --no-server-header"]
