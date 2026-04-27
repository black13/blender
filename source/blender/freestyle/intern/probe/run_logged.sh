#!/bin/bash
# Wrapper around freestyle_raw_probe that captures reproducibility metadata
# alongside the JSONL logs the probe produces. Writes run_info.json into the
# log directory next to the probe's own manifest.json.
#
# Usage:
#   run_logged.sh <log_dir> [probe_args...]
#
# The probe is expected to be on the caller's PATH or at the path printed by
# `freestyle_probe_locate`. Override with FREESTYLE_PROBE env var.
#
# Exit code is the probe's exit code.

set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "usage: $0 <log_dir> [probe_args...]" >&2
  exit 2
fi

LOG_DIR="$1"
shift

PROBE="${FREESTYLE_PROBE:-}"
if [ -z "$PROBE" ]; then
  # Try common build locations in priority order.
  for candidate in \
    "$(pwd)/build_probe_log/bin/freestyle_raw_probe" \
    "$(pwd)/build_darwin/bin/freestyle_raw_probe" \
    "$(pwd)/build/bin/freestyle_raw_probe" \
    "$(dirname "$0")/../../../../build_probe_log/bin/freestyle_raw_probe"
  do
    if [ -x "$candidate" ]; then
      PROBE="$candidate"
      break
    fi
  done
fi

if [ -z "$PROBE" ] || [ ! -x "$PROBE" ]; then
  echo "error: freestyle_raw_probe not found. Set FREESTYLE_PROBE=<path>" >&2
  exit 2
fi

mkdir -p "$LOG_DIR"

# Capture build / fixture / environment metadata into run_info.json.
# The probe will write its own manifest.json on init, separately.
GIT_REV="$(git -C "$(dirname "$PROBE")"/../../.. rev-parse --short HEAD 2>/dev/null || echo unknown)"
GIT_BRANCH="$(git -C "$(dirname "$PROBE")"/../../.. rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)"
TIMESTAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
HOST="$(hostname 2>/dev/null || echo unknown)"
USER_NAME="$(whoami 2>/dev/null || echo unknown)"
PROBE_SHA="$(shasum -a 256 "$PROBE" | awk '{print $1}')"
ARGS_JSON="["
first=1
for a in "$@"; do
  esc=$(printf '%s' "$a" | sed 's/\\/\\\\/g; s/"/\\"/g')
  if [ "$first" -eq 1 ]; then
    ARGS_JSON="${ARGS_JSON}\"${esc}\""
    first=0
  else
    ARGS_JSON="${ARGS_JSON},\"${esc}\""
  fi
done
ARGS_JSON="${ARGS_JSON}]"

# Try to detect a fixture path among the args (anything ending in .3DS / .obj).
FIXTURE=""
for a in "$@"; do
  case "$a" in
    *.3DS|*.3ds|*.obj|*.OBJ)
      FIXTURE="$a"
      break
      ;;
  esac
done
FIXTURE_SHA="none"
if [ -n "$FIXTURE" ] && [ -f "$FIXTURE" ]; then
  FIXTURE_SHA="$(shasum -a 256 "$FIXTURE" | awk '{print $1}')"
fi

cat > "$LOG_DIR/run_info.json" <<EOF
{
  "source": "blender_3_6_23",
  "git_branch": "${GIT_BRANCH}",
  "git_rev": "${GIT_REV}",
  "timestamp": "${TIMESTAMP}",
  "host": "${HOST}",
  "user": "${USER_NAME}",
  "probe": "${PROBE}",
  "probe_sha256": "${PROBE_SHA}",
  "fixture": "${FIXTURE}",
  "fixture_sha256": "${FIXTURE_SHA}",
  "argv": ${ARGS_JSON}
}
EOF

echo "run_info: $LOG_DIR/run_info.json"

# Run the probe with logging enabled.
FREESTYLE_LOG_DIR="$LOG_DIR" "$PROBE" "$@"
PROBE_EXIT=$?

# Count events for a quick sanity report.
TOTAL=0
for f in "$LOG_DIR"/*.jsonl; do
  [ -f "$f" ] || continue
  N=$(wc -l < "$f" | tr -d ' ')
  TOTAL=$((TOTAL + N))
done
echo "OK: wrote $TOTAL records in $(ls "$LOG_DIR"/*.jsonl 2>/dev/null | wc -l | tr -d ' ') stage files"

exit $PROBE_EXIT
