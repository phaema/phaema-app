#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Scans PHAEMA with ZAP signed out, then as each role in zap-sessions.txt (made by sessions.py). Run by
# .github/workflows/zap.yml from the top of the repository, with ZAP_IMAGE set.
#
# ZAP itself sometimes stops without a report, or gives one with nothing in it. Neither is a result, so that scan is
# run once more; if it happens again the run fails. Alerts set to FAIL in rules.tsv are never retried.
# Reports go to reports/, and ZAP's own logs for every attempt to reports/logs/.
set -uo pipefail

: "${ZAP_IMAGE:?Set ZAP_IMAGE to the ZAP image to use}"
attempts=2
found=""
broken=""

mkdir -p reports/logs && chmod 777 reports

# zap-baseline.py throws away ZAP's error output. This keeps it in a file, then runs the scan as usual.
# shellcheck disable=SC2016  # expanded inside the container, not here
keep_errors='sed -i "s|^/zap/zap.sh .*|& 2>>/home/zap/zap-errors.log|" /zap/zap-x.sh; exec zap-baseline.py "$@"'

run_zap() {  # name, start address, Cookie header ("" when signed out), attempt; returns zap-baseline.py's status
  local name=$1 target=$2 cookie=$3 log="reports/logs/$1-$4" status
  local config="-config spider.postform=false"  # follow links and GET forms only: no changes, no signing out
  if [ -n "$cookie" ]; then
    config="$config -config replacer.full_list(0).description=session"
    config="$config -config replacer.full_list(0).enabled=true"
    config="$config -config replacer.full_list(0).matchtype=REQ_HEADER"
    config="$config -config replacer.full_list(0).matchstr=Cookie"
    config="$config -config replacer.full_list(0).regex=false"
    config="$config -config replacer.full_list(0).replacement=$cookie"
  fi
  rm -f "reports/$name.html" "reports/$name.json"
  docker rm -f zap-scan >/dev/null 2>&1
  docker run --name zap-scan --network host -v "$PWD/reports:/zap/wrk:rw" -v "$PWD/.github/zap:/zap/rules:ro" \
    --entrypoint bash "$ZAP_IMAGE" -c "$keep_errors" zap-baseline.py \
    -t "$target" -m 5 -I -c /zap/rules/rules.tsv -r "$name.html" -J "$name.json" -z "$config"
  status=$?
  docker cp zap-scan:/home/zap/.ZAP/zap.log "$log-zap.log" >/dev/null 2>&1
  docker cp zap-scan:/home/zap/zap-errors.log "$log-errors.log" >/dev/null 2>&1
  docker rm -f zap-scan >/dev/null 2>&1
  return "$status"
}

has_alerts() {  # A real report always lists some alerts, if only those accepted in rules.tsv. None means ZAP recorded nothing.
  [ -s "$1" ] && [ "$(jq '[.site[]?.alerts[]?] | length' "$1" 2>/dev/null || echo 0)" -gt 0 ]
}

scan() {  # name, start address, Cookie header
  local name=$1 attempt status problem
  for attempt in $(seq "$attempts"); do
    echo "::group::$name, attempt $attempt"
    run_zap "$name" "$2" "$3" "$attempt"
    status=$?
    echo "::endgroup::"
    # 0 clean, 1 an alert set to FAIL, 2 warnings only; 3 and anything else mean ZAP itself failed.
    if [ "$status" -gt 2 ]; then
      problem="ZAP stopped without finishing (status $status)"
    elif ! has_alerts "reports/$name.json"; then
      problem="ZAP's report is missing or empty (status $status)"
    else
      if [ "$status" -eq 1 ]; then found="$found $name"; fi
      return
    fi
    echo "::warning::$name, attempt $attempt: $problem. Its logs are in the zap-reports artifact."
    echo "::group::$name, attempt $attempt: the end of ZAP's own logs"
    tail -n 40 "reports/logs/$name-$attempt-errors.log" "reports/logs/$name-$attempt-zap.log" 2>/dev/null
    free -m 2>/dev/null
    echo "::endgroup::"
  done
  broken="$broken $name"
}

scan signed-out http://localhost:8000/ ""
while read -r role cookie <&3; do
  case "$role" in
    tenant) start=http://localhost:8000/tenant/ ;;
    contractor) start=http://localhost:8000/contractor/ ;;
    *) start=http://localhost:8000/ ;;
  esac
  scan "$role" "$start" "$cookie"
done 3< zap-sessions.txt

if [ -n "$found" ]; then echo "::error::ZAP found alerts set to FAIL for:$found"; fi
if [ -n "$broken" ]; then echo "::error::Not scanned, because ZAP itself failed $attempts times, for:$broken"; fi
[ -z "$found$broken" ]
