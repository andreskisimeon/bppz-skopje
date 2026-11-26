# Production / demo image: Django + gunicorn, WeasyPrint (PDF) and mdbtools (Access import).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=8000

RUN apt-get update \
 && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 fonts-dejavu-core fonts-liberation mdbtools postgresql-client \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN DJANGO_SECRET_KEY=build POSTGRES_PASSWORD=build python manage.py collectstatic --noinput -v0 \
 && useradd --system --create-home --uid 1000 app && mkdir -p /data/dokumenti && chown -R app /data /app

USER app
ENV DOCUMENTS_ROOT=/data/dokumenti
EXPOSE 8000
CMD ["sh", "deploy/start.sh"]
