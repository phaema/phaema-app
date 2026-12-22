# SPDX-License-Identifier: AGPL-3.0-or-later
# PostgreSQL 17 with PostGIS, built on the official multi-architecture postgres image
# so it runs natively on Apple Silicon as well as on Intel/AMD servers.
FROM postgres:17-bookworm

# A new day fetches the security updates again (see the main Dockerfile).
ARG PHAEMA_PARTS_FETCHED=""
ENV PHAEMA_PARTS_FETCHED=$PHAEMA_PARTS_FETCHED

# PostgreSQL is named here as well, so that both come from the same day's packages. The base image can hold an older
# PostgreSQL than the one the newest PostGIS was built for, and PostGIS then does not load.
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-17 postgresql-client-17 postgresql-17-postgis-3 \
    && rm -rf /var/lib/apt/lists/*

# Prove that PostGIS loads, in a throwaway database. If it does not, the build stops and what is running is kept.
RUN install -d -o postgres /tmp/check \
    && gosu postgres initdb -D /tmp/check/data > /dev/null \
    && gosu postgres pg_ctl -D /tmp/check/data -l /tmp/check/log -o "-k /tmp/check -c listen_addresses=''" -w start \
    && gosu postgres psql -h /tmp/check -d postgres -v ON_ERROR_STOP=1 -c "CREATE EXTENSION postgis" \
        -c "SELECT version(), postgis_full_version()" \
    && gosu postgres pg_ctl -D /tmp/check/data -m fast -w stop \
    && rm -rf /tmp/check

COPY init-postgis.sql /docker-entrypoint-initdb.d/
