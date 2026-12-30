FROM python:3.15-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --no-create-home score
COPY . .
ENV SCORE_ENV=production
# Build the manifest using the runtime storage. No deployment secrets or DB needed.
RUN DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(48))')" \
    SITE_HOST=site.invalid API_HOST=api.invalid \
    POSTGRES_DB=build POSTGRES_USER=build POSTGRES_PASSWORD=build \
    python manage.py collectstatic --noinput
USER score
# Log paths without OAuth codes, state or player names from query strings.
CMD ["gunicorn", "score.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--keep-alive", "10", "--access-logfile", "-", "--access-logformat", "%(t)s %(m)s %(U)s %(s)s %(L)s", "--no-control-socket"]
