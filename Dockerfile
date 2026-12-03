# SPDX-License-Identifier: AGPL-3.0-or-later
# PHAEMA application image, on Debian 13 (trixie: GDAL 3.10, Tesseract 5). Builds natively on Apple Silicon (arm64)
# and on Intel/AMD servers.
FROM python:3.12-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends gdal-bin tesseract-ocr tesseract-ocr-eng tesseract-ocr-cym \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN useradd --create-home phaema && mkdir -p /app/media /app/staticfiles && chown -R phaema /app
USER phaema

RUN PHAEMA_ALLOW_DEV_SECRET_KEY=True python manage.py collectstatic --noinput

# What this image was built from, shown on the Help page (./phaema.sh start and update pass these). Last, so a new
# commit or date does not rebuild the layers above.
ARG PHAEMA_BUILD_COMMIT=""
ARG PHAEMA_BUILD_DATE=""
ENV PHAEMA_BUILD_COMMIT=$PHAEMA_BUILD_COMMIT \
    PHAEMA_BUILD_DATE=$PHAEMA_BUILD_DATE

EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn phaema.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 300"]
