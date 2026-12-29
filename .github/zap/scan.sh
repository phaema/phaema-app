#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Scans PHAEMA with ZAP signed out, then as each role in zap-sessions.txt (made by sessions.py). Run by
# .github/workflows/zap.yml from the top of the repository, with ZAP_IMAGE set.
#
# ZAP itself sometimes stops without a report, or gives one with nothing in it. Neither is a result, so that scan is
# run once more; if it happens again the run fails. Alerts set to FAIL in rules.tsv are never retried. The run also
# fails if a role was no longer signed in when its scan ended, because the scan then missed that role's pages.
# Reports go to reports/, and ZAP's own logs for every attempt to reports/logs/.
set -uo pipefail

: "${ZAP_IMAGE:?Set ZAP_IMAGE to the ZAP image to use}"
attempts=2
found=""
broken=""
signed_out=""

mkdir -p reports/logs && chmod 777 reports

# Run inside the container before the scan:
# - zap-baseline.py throws away ZAP's error output; this keeps it in a file.
# - ZAP's spider submits forms unless its job in the scan plan says not to ("-config spider.postform" is overridden),
#   and zap-baseline.py has no option for it. Left alone, it presses Sign out and scans the rest signed out.
# shellcheck disable=SC2016  # expanded inside the container, not here
prepare='sed -i "s|^/zap/zap.sh .*|& 2>>/home/zap/zap-errors.log|" /zap/zap-x.sh
sed -i "/^def get_af_spider(/,/^def /s/.maxDuration.: mins/&, \"postForm\": False, \"logoutAvoidance\": True/" /zap/zap_common.py
exec zap-baseline.py "$@"'

run_zap() {  # name, start address, Cookie header ("" when signed out), attempt; returns zap-baseline.py's status
  local name=$1 target=$2 cookie=$3 log="reports/logs/$1-$4" status
  local config=""
  if [ -n "$cookie" ]; then
    config="-config replacer.full_list(0).description=session"
    config="$config -config replacer.full_list(0).enabled=true"
    config="$config -config replacer.full_list(0).matchtype=REQ_HEADER"
    config="$config -config replacer.full_list(0).matchstr=Cookie"
    config="$config -config replacer.full_list(0).regex=false"
    config="$config -config replacer.full_list(0).replacement=$cookie"
  fi
  rm -f "reports/$name.html" "reports/$name.json" reports/zap.yaml
  docker rm -f zap-scan >/dev/null 2>&1
  # Following links stops after 5 minutes (-m); reading the answers has no limit of its own, so stop the whole scan at 20.
  timeout --kill-after=30 20m docker run --name zap-scan --network host -v "$PWD/reports:/zap/wrk:rw" -v "$PWD/.github/zap:/zap/rules:ro" \
    --entrypoint bash "$ZAP_IMAGE" -c "$prepare" zap-baseline.py \
    -t "$target" -m 5 -I -c /zap/rules/rules.tsv -r "$name.html" -J "$name.json" ${config:+-z "$config"}
  status=$?
  docker cp zap-scan:/home/zap/.ZAP/zap.log "$log-zap.log" >/dev/null 2>&1
  docker cp zap-scan:/home/zap/zap-errors.log "$log-errors.log" >/dev/null 2>&1
  docker rm -f zap-scan >/dev/null 2>&1
  return "$status"
}

has_alerts() {  # A real report always lists some alerts, if only those accepted in rules.tsv. None means ZAP recorded nothing.
  [ -s "$1" ] && [ "$(jq '[.site[]?.alerts[]?] | length' "$1" 2>/dev/null || echo 0)" -gt 0 ]
}

signed_in() {  # start address, Cookie header: the start page opens, or leads to a page that is not for signing in
  [ -z "$2" ] && return
  # A start page may send people on, as the tenant portal does for a tenant with one agreement.
  case "$(curl -sL --max-redirs 5 -o /dev/null -w '%{http_code} %{url_effective}' -H "Cookie: $2" "$1")" in
    *login* | *sign-in*) return 1 ;;
    "200 "*) return 0 ;;
    *) return 1 ;;
  esac
}

scan() {  # name, start address, Cookie header
  local name=$1 attempt status problem
  for attempt in $(seq "$attempts"); do
    echo "::group::$name, attempt $attempt"
    run_zap "$name" "$2" "$3" "$attempt"
    status=$?
    echo "::endgroup::"
    if ! grep -q "postForm: false" reports/zap.yaml 2>/dev/null; then  # zap-baseline.py leaves its plan here
      echo "::error::ZAP's scan plan does not turn off submitting forms; see prepare in .github/zap/scan.sh"
      exit 1
    fi
    # 0 clean, 1 an alert set to FAIL, 2 warnings only; 3 and anything else mean ZAP itself failed.
    if [ "$status" -gt 2 ]; then
      problem="ZAP stopped without finishing (status $status)"
    elif ! has_alerts "reports/$name.json"; then
      problem="ZAP's report is missing or empty (status $status)"
    else
      if [ "$status" -eq 1 ]; then found="$found $name"; fi
      if ! signed_in "$2" "$3"; then signed_out="$signed_out $name"; fi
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
if [ -n "$signed_out" ]; then echo "::error::No longer signed in when the scan ended, so not fully scanned:$signed_out"; fi
[ -z "$found$broken$signed_out" ]
