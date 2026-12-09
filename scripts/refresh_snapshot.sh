#!/bin/bash
# Weekly gov24 snapshot refresh. Runs locally (launchd) or in GitHub Actions.
# Key: $GOV24_SERVICE_KEY (Actions secret), or $GOV24_KEY_CMD whose output is the key. Never printed.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=data/snapshot.json.gz
NEW="$(mktemp -d)/snapshot.json.gz"
NOTIFY="${GOV24_NOTIFY_CMD:-}"  # optional: command that takes one message argument

if [ -z "${GOV24_SERVICE_KEY:-}" ]; then
  [ -n "${GOV24_KEY_CMD:-}" ] || { echo "set GOV24_SERVICE_KEY or GOV24_KEY_CMD" >&2; exit 1; }
  GOV24_SERVICE_KEY="$(eval "$GOV24_KEY_CMD")"
fi
export GOV24_SERVICE_KEY
python3 -m engine.snapshot "$NEW"
unset GOV24_SERVICE_KEY

count() { python3 -c "import sys;from engine.snapshot import load_snapshot;print(len(load_snapshot(sys.argv[1])['services']))" "$1"; }
new_n=$(count "$NEW")
old_n=0
[ -f "$OUT" ] && old_n=$(count "$OUT")

# Optional: append a rough call count (3 endpoints x pages) for checking portal quota use.
if [ -n "${GOV24_USAGE_LOG:-}" ]; then
  printf '%s\tgov24/v3 snapshot\t%s\n' "$(date +%F)" "$((3 * (new_n / 1000 + 1)))" >> "$GOV24_USAGE_LOG"
fi

if [ "$old_n" -gt 0 ] && [ $((new_n * 100)) -lt $((old_n * 80)) ]; then
  msg="benefit-checklist: 스냅샷 건수 급감 ${old_n}→${new_n}, 반영 안 함"
  echo "$msg" >&2
  [ -n "$NOTIFY" ] && $NOTIFY "$msg" || true
  exit 1
fi
mv "$NEW" "$OUT"
git add "$OUT"
git diff --cached --quiet || git commit -qm "data: gov24 snapshot $(date +%F) (${new_n})"
if [ "${BENEFIT_PUSH:-0}" = 1 ]; then git push -q; fi
echo "snapshot ${old_n} -> ${new_n}"
