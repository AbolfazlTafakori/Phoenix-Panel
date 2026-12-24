FROM python:3.12-slim
# Two arenas are enough for a handful of threads; glibc would keep one for each.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MALLOC_ARENA_MAX=2
WORKDIR /srv
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && useradd --create-home phoenix && mkdir /srv/backups && chown phoenix /srv/backups
COPY backend /srv/backend
COPY frontend /srv/frontend
RUN chmod -R u=rwX,go=rX /srv/backend /srv/frontend
USER phoenix
WORKDIR /srv/backend
CMD ["uvicorn","access:app","--host","0.0.0.0","--port","8000","--no-proxy-headers","--no-access-log"]
