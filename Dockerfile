FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && useradd --create-home phoenix && mkdir /srv/backups && chown phoenix /srv/backups
COPY backend /srv/backend
COPY frontend /srv/frontend
RUN chmod -R u=rwX,go=rX /srv/backend /srv/frontend
USER phoenix
WORKDIR /srv/backend
CMD ["uvicorn","access:app","--host","0.0.0.0","--port","8000","--no-proxy-headers","--no-access-log"]
