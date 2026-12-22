#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Simple control script for running PHAEMA with Docker Compose.
set -euo pipefail
cd "$(dirname "$0")"

# Backups hold every record, so only the account that runs PHAEMA may read them. The folder is closed to everyone
# else, which covers backups already in it, and files written from here on are private too.
private_backups() {
  mkdir -p backups
  chmod 700 backups || echo "Warning: could not limit who can read the backups folder. Check who owns it."
  umask 077
}

usage() {
  cat <<'EOF'
Usage: ./phaema.sh <command>

  start        Build (if needed) and start PHAEMA at http://localhost:8000
  stop         Stop PHAEMA (your data is kept)
  update       Go to the newest PHAEMA release, rebuild and restart (test sites: the latest code on main)
               (--main or --release to choose; PHAEMA_UPDATE_FROM=main|releases in .env sets the default)
  admin        Create a user who can sign in and manage data
  demo-data    Load the fictional Exampleton demonstration estate
  import-inspire FILE  Import HM Land Registry INSPIRE parcels from a zip file
  reminders    Send any lease event reminders that are due now
  logs         Show live logs (press Ctrl+C to stop watching)
  status       Show whether PHAEMA is running
  health       Check that PHAEMA is working properly (--alert: email administrators about problems)
  backup       Save a copy of the database and uploaded files to the backups folder
  restore FILE Replace ALL data with a database backup (and its matching files backup, if any)
  restore-test [FILE]  Restore a backup (the newest if none given) into a separate database, check it
               against the live one and record the result. Live data is not touched.
  prune-backups N  Keep only the newest N backups
  orphan-files [--delete]  List stored files that no record uses (older than a day); --delete removes them
  reset-demo   Test sites only: wipe everything, reload the demo data and keep the sign-ins
               (--if-due: only if PHAEMA_DEMO_RESET_HOURS have passed since the last reset)
  reset-data   DELETE all data and start with an empty database
EOF
}

compose() { ensure_secret_key; docker compose "$@"; }

wait_ready() {
  for _ in $(seq 1 150); do
    curl -fs http://localhost:8000/health/ >/dev/null 2>&1 && return 0
    sleep 2
  done
  return 1
}

env_value() { { grep -E "^$1=" .env 2>/dev/null || true; } | tail -n 1 | cut -d= -f2-; }

# PHAEMA will not start without a long random secret key. Make one in .env the first time.
ensure_secret_key() {
  if [ -z "$(env_value SECRET_KEY)" ]; then
    [ -f .env ] || { touch .env; chmod 600 .env; }
    echo "SECRET_KEY=$(LC_ALL=C tr -dc 'A-Za-z0-9' < /dev/urandom | head -c 60)" >> .env
    echo "Made a secret key for this PHAEMA in .env (keep that file private)."
  fi
}

case "${1:-}" in
  start)
    ensure_secret_key
    # Record what is being built, for Help, About this installation.
    PHAEMA_BUILD_COMMIT="$(git rev-parse --short HEAD 2>/dev/null || true)"
    PHAEMA_BUILD_DATE="$(date -u +%Y-%m-%d)"
    export PHAEMA_BUILD_COMMIT PHAEMA_BUILD_DATE
    compose up -d --build
    echo "Waiting for PHAEMA to start..."
    # The first start sets up the whole database, which takes a few minutes on a small server.
    if wait_ready; then echo "PHAEMA is running: open http://localhost:8000"; exit 0; fi
    echo "PHAEMA has not started yet. Check './phaema.sh logs'." ; exit 1 ;;
  stop)    compose down ;;
  update)
    # Live sites run releases; test sites (PHAEMA_DEMO_SITE=True) follow main. .env or an option can change that.
    from="$(env_value PHAEMA_UPDATE_FROM)"
    if [ -z "$from" ]; then
      case "$(env_value PHAEMA_DEMO_SITE)" in [Tt]rue|1|[Yy]es) from=main ;; *) from=releases ;; esac
    fi
    case "${2:-}" in --main) from=main ;; --release) from=releases ;; "") ;; *) usage; exit 1 ;; esac
    if [ "$from" = main ]; then
      git fetch --quiet origin main
      git checkout --quiet main
      git merge --ff-only --quiet origin/main
      echo "Updating to the latest code on main ($(git rev-parse --short HEAD))."
    else
      git fetch --quiet --tags origin
      # Newest release tag; versionsort.suffix puts 1.0.0-beta.1 before 1.0.0.
      tag="$(git -c versionsort.suffix=- tag --list 'V[0-9]*' --sort=-v:refname | head -n 1)"
      [ -n "$tag" ] || { echo "No PHAEMA release found. Check the internet connection, or use './phaema.sh update --main'."; exit 1; }
      if [ "$(git rev-parse HEAD)" = "$(git rev-parse "$tag^{commit}")" ]; then
        echo "Already on the newest release, $tag. Nothing to do."; exit 0
      fi
      if ! git merge-base --is-ancestor HEAD "$tag"; then
        echo "This installation runs newer code than the newest release, $tag (it has been following main)."
        echo "Going back to $tag could break the database, so nothing was changed. Either wait for the next"
        echo "release and run this again, or keep following main with PHAEMA_UPDATE_FROM=main in .env."
        exit 1
      fi
      git checkout --quiet "$tag"
      echo "Updating to release $tag."
    fi
    "$0" start ;;
  admin)   compose exec web python manage.py createsuperuser ;;
  demo-data) compose exec web python manage.py load_demo_data "${@:2}" ;;
  import-inspire)
    [ -f "${2:-}" ] || { echo "Usage: ./phaema.sh import-inspire path/to/inspire.zip"; exit 1; }
    compose cp "$2" web:/tmp/inspire-upload
    compose exec web python manage.py import_inspire /tmp/inspire-upload ;;
  reminders) compose exec web python manage.py send_reminders "${@:2}" ;;
  logs)    compose logs -f ;;
  status)  compose ps ;;
  health)  compose exec -T web python manage.py check_health "${@:2}" ;;
  backup)
    private_backups
    stamp="$(date +%Y%m%d-%H%M%S)"
    file="backups/phaema-$stamp.sql.gz"
    compose exec -T db pg_dump -U phaema phaema | gzip > "$file"
    compose exec -T web tar -czf - -C /app media > "backups/media-$stamp.tar.gz"
    compose exec -T web python manage.py record_backup "$(basename "$file")"
    echo "Saved $file and backups/media-$stamp.tar.gz" ;;
  restore-test)
    file="${2:-$(ls -1t backups/phaema-*.sql.gz 2>/dev/null | head -n 1)}"
    [ -f "$file" ] || { echo "No backup found. Usage: ./phaema.sh restore-test [backups/phaema-YYYYMMDD-HHMMSS.sql.gz]"; exit 1; }
    echo "Restoring $file into a separate test database (live data is not touched)..."
    began=$(date +%s)
    testdb=phaema_restore_test
    compose exec -T db psql -U phaema -d postgres -q -c "DROP DATABASE IF EXISTS $testdb WITH (FORCE);" -c "CREATE DATABASE $testdb OWNER phaema;"
    gunzip -c "$file" | compose exec -T db psql -U phaema -d "$testdb" -q -v ON_ERROR_STOP=1 >/dev/null
    media="${file/phaema-/media-}"; media="${media%.sql.gz}.tar.gz"
    list=()
    if [ -f "$media" ]; then
      tar -tzf "$media" > backups/.restore-test-files   # also proves the files backup can be read in full
      compose cp backups/.restore-test-files web:/tmp/restore-test-files
      list=(--media-list /tmp/restore-test-files)
    else
      echo "No matching files backup ($media): only the database is checked."
    fi
    secs=$(( $(date +%s) - began ))
    result=0
    compose exec -T web python manage.py restore_report --database "$testdb" --seconds "$secs" --record "${list[@]}" || result=$?
    compose exec -T db psql -U phaema -d postgres -q -c "DROP DATABASE IF EXISTS $testdb WITH (FORCE);"
    rm -f backups/.restore-test-files
    exit "$result" ;;
  restore)
    [ -f "${2:-}" ] || { echo "Usage: ./phaema.sh restore backups/phaema-YYYYMMDD-HHMMSS.sql.gz"; exit 1; }
    read -r -p "This REPLACES ALL PHAEMA data with $2. Type RESTORE to confirm: " answer
    [ "$answer" = "RESTORE" ] || { echo "Cancelled."; exit 1; }
    compose stop web scheduler
    compose exec -T db psql -U phaema -d postgres -q -c "DROP DATABASE IF EXISTS phaema WITH (FORCE);" -c "CREATE DATABASE phaema OWNER phaema;"
    gunzip -c "$2" | compose exec -T db psql -U phaema -d phaema -q -v ON_ERROR_STOP=1 >/dev/null
    compose start web scheduler
    media="${2/phaema-/media-}"; media="${media%.sql.gz}.tar.gz"
    if [ -f "$media" ]; then
      compose exec -T -u root web sh -c 'rm -rf /app/media/* && tar -xzf - -C /app && chown -R phaema /app/media' < "$media"
      echo "Restored $2 and $media"
    else
      echo "Restored $2 (no matching files backup found)"
    fi ;;
  reset-demo)
    case "$(env_value PHAEMA_DEMO_SITE)" in
      [Tt]rue|1|[Yy]es) ;;
      *) echo "reset-demo only runs on a test site (PHAEMA_DEMO_SITE=True in .env)."; exit 1 ;;
    esac
    private_backups
    stamp=backups/.last-demo-reset
    if [ "${2:-}" = "--if-due" ]; then
      hours="$(env_value PHAEMA_DEMO_RESET_HOURS)"; hours="${hours:-48}"
      [ -n "$(find "$stamp" -mmin -$((hours * 60 - 30)) 2>/dev/null)" ] && exit 0
    fi
    echo "$(date '+%F %T') Resetting the test site"
    "$0" backup
    compose exec -T web python manage.py demo_accounts export > backups/demo-accounts.json
    compose stop web scheduler
    compose exec -T db psql -U phaema -d postgres -q -c "DROP DATABASE IF EXISTS phaema WITH (FORCE);" -c "CREATE DATABASE phaema OWNER phaema;"
    compose run --rm --no-deps -T -u root web sh -c 'rm -rf /app/media/* && chown phaema /app/media'
    compose start web scheduler
    wait_ready || { echo "PHAEMA did not come back. Check './phaema.sh logs'."; exit 1; }
    compose exec -T web python manage.py load_demo_data
    compose exec -T web python manage.py demo_accounts import < backups/demo-accounts.json
    touch "$stamp"
    echo "$(date '+%F %T') Test site reset" ;;
  orphan-files) compose exec -T web python manage.py orphan_files "${@:2}" ;;
  prune-backups)
    keep="${2:-14}"
    ls -1t backups/phaema-*.sql.gz 2>/dev/null | tail -n +"$((keep + 1))" | xargs -r rm -f
    ls -1t backups/media-*.tar.gz 2>/dev/null | tail -n +"$((keep + 1))" | xargs -r rm -f ;;
  reset-data)
    read -r -p "This deletes ALL PHAEMA data. Type DELETE to confirm: " answer
    [ "$answer" = "DELETE" ] || { echo "Cancelled."; exit 1; }
    compose down -v && "$0" start ;;
  *) usage ;;
esac
