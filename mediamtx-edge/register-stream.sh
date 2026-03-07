#!/bin/sh
# Called by MediaMTX runOnReady with MTX_PATH set (e.g. live/livestream). Registers this stream at this edge with the registry.
[ -z "$MTX_PATH" ] && exit 0
[ -z "$REGISTRY_URL" ] && REGISTRY_URL="http://registry:8000"
[ -z "$EDGE_HOSTNAME" ] && exit 0
# Extract stream_id from path "live/<stream_id>"
stream_id="${MTX_PATH#live/}"
[ -z "$stream_id" ] && exit 0
if [ -n "$EDGE_PORT" ]; then
  BODY="{\"stream_id\":\"$stream_id\",\"edge_hostname\":\"$EDGE_HOSTNAME\",\"edge_port\":$EDGE_PORT}"
else
  BODY="{\"stream_id\":\"$stream_id\",\"edge_hostname\":\"$EDGE_HOSTNAME\"}"
fi
curl -sf -X POST "$REGISTRY_URL/streams" -H "Content-Type: application/json" -d "$BODY"
