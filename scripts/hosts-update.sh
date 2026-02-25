#!/usr/bin/env sh
# Add or remove livestream service hostnames in /etc/hosts so the camera and
# browser can use the same hostnames as Docker (mediamtx, registry, edge1, etc.).
# Usage: scripts/hosts-update.sh add | remove
# Requires: sudo for writing /etc/hosts (macOS/Linux).

set -e

HOSTS_FILE="${HOSTS_FILE:-/etc/hosts}"
MARKER_START="# --- livestream local dev (make hosts-add) ---"
MARKER_END="# --- end livestream local dev ---"
HOSTS_LINE="127.0.0.1 mediamtx mediamtx2 mediamtx3 registry edge1 edge2 edge3 controller viewer"

case "${1:-}" in
  add)
    if grep -q "livestream local dev" "$HOSTS_FILE" 2>/dev/null; then
      echo "Livestream hosts block already present in $HOSTS_FILE"
      exit 0
    fi
    echo "Adding livestream hosts to $HOSTS_FILE (may prompt for sudo)"
    {
      echo ""
      echo "$MARKER_START"
      echo "$HOSTS_LINE"
      echo "$MARKER_END"
    } | sudo tee -a "$HOSTS_FILE" >/dev/null
    echo "Done. You can now use mediamtx, registry, viewer, etc. on this machine."
    ;;
  remove)
    if ! grep -q "livestream local dev" "$HOSTS_FILE" 2>/dev/null; then
      echo "No livestream hosts block found in $HOSTS_FILE"
      exit 0
    fi
    echo "Removing livestream hosts from $HOSTS_FILE (may prompt for sudo)"
    awk -v start="$MARKER_START" -v end="$MARKER_END" '
      $0 ~ start { skip=1; next }
      $0 ~ end   { skip=0; next }
      !skip      { print }
    ' "$HOSTS_FILE" | sudo tee "$HOSTS_FILE.new" >/dev/null
    sudo mv "$HOSTS_FILE.new" "$HOSTS_FILE"
    echo "Done."
    ;;
  status)
    if grep -q "livestream local dev" "$HOSTS_FILE" 2>/dev/null; then
      echo "Livestream hosts block is present in $HOSTS_FILE"
      grep -A 1 "livestream local dev (make hosts-add)" "$HOSTS_FILE" | tail -1 || true
    else
      echo "Livestream hosts block is not in $HOSTS_FILE (run: make hosts-add)"
    fi
    ;;
  *)
    echo "Usage: $0 add | remove | status" >&2
    exit 1
    ;;
esac
