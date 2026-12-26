# One image, one web service: Django serves the API and the built React app.

FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist
# Writes .gz copies, which WhiteNoise sends to browsers that accept them.
RUN python -m whitenoise.compress --quiet /app/frontend/dist

RUN useradd --create-home app && chown app /app/backend
USER app
ENV PORT=10000
EXPOSE 10000
# One worker, because the forecast cache lives in process memory. Threads handle concurrency.
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn config.wsgi --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 120 --access-logfile -"]
