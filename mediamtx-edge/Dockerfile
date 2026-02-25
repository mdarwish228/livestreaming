# Edge: registers with registry, HLS/WebRTC only, path routing origin/stream
FROM bluenviron/mediamtx:latest AS mt
FROM alpine:3.19
RUN apk add --no-cache curl
COPY --from=mt / /
COPY entrypoint.sh /entrypoint.sh
COPY mediamtx-edge-base.yml /mediamtx-edge.yml
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
CMD ["/mediamtx-edge.yml"]
