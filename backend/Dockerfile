FROM python:3.12.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY alembic.ini .
COPY migrations migrations
USER 65534:65534
CMD ["sh","-ec","alembic upgrade head && exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000 --ws websockets --ws-max-size 65536 --no-access-log"]

FROM runtime AS telephone
USER root
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng && rm -rf /var/lib/apt/lists/*
USER 65534:65534

FROM runtime AS test
USER root
COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt
COPY tests tests
USER 65534:65534
CMD ["python","-m","pytest","-q","-p","no:cacheprovider"]
