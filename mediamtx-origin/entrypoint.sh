#!/bin/sh
set -e
if [ -n "$REGISTRY_ORIGIN_HOSTNAME" ]; then
  REGISTRY_URL="${REGISTRY_URL:-http://registry:8000}"
  echo "Waiting for registry..."
  while ! curl -sf "$REGISTRY_URL/health"; do sleep 2; done
  BODY="{\"hostname\": \"$REGISTRY_ORIGIN_HOSTNAME\"}"
  echo "Registering origin: $BODY"
  curl -sf -X POST "$REGISTRY_URL/origins" \
    -H "Content-Type: application/json" \
    -d "$BODY"
  echo
  # Generate config with runOnReady hook to register stream-origin when publisher connects
  if [ -f /mediamtx.yml.template ]; then
    REGISTRY_URL="${REGISTRY_URL:-http://registry:8000}"
    sed -e "s|__REGISTRY_URL__|$REGISTRY_URL|g" -e "s|__REGISTRY_ORIGIN_HOSTNAME__|$REGISTRY_ORIGIN_HOSTNAME|g" \
      /mediamtx.yml.template > /mediamtx.yml
    exec /mediamtx /mediamtx.yml
  fi
fi
exec /mediamtx "$@"
