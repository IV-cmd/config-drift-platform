FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/control-plane

COPY requirements.txt .
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssh-client \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 --user-group control-plane \
    && chown control-plane:control-plane /srv/control-plane
COPY app/ app/
COPY alembic.ini .
COPY migrations/ migrations/

USER control-plane
EXPOSE 8000
CMD ["python", "-m", "app"]
