#!/bin/sh
set -e
if [ -n "$EDGE_HOSTNAME" ]; then
  REGISTRY_URL="${REGISTRY_URL:-http://registry:8000}"
  echo "Waiting for registry..."
  while ! curl -sf "$REGISTRY_URL/health"; do sleep 2; done
  BODY="{\"hostname\": \"$EDGE_HOSTNAME\"}"
  if [ -n "$EDGE_PORT" ]; then
    BODY="{\"hostname\": \"$EDGE_HOSTNAME\", \"port\": $EDGE_PORT}"
  fi
  echo "Registering edge: $BODY"
  curl -sf -X POST "$REGISTRY_URL/edges" \
    -H "Content-Type: application/json" \
    -d "$BODY"
  echo
fi
exec /mediamtx "$@"
