FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn
COPY src ./src
ENV PYTHONPATH=/app/src CARPOOL_DB=/data/carpool.db CARPOOL_SEED_DEMO=1
RUN mkdir -p /data
EXPOSE 8000
# One worker, because SQLite is a single file. Hosts such as Render provide $PORT.
CMD gunicorn --workers 1 --bind 0.0.0.0:${PORT:-8000} "carpool:create_app()"
