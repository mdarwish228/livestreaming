# Custom MediaMTX image that registers as an origin with the registry before starting
FROM bluenviron/mediamtx:latest AS mt
FROM alpine:3.19
RUN apk add --no-cache curl ffmpeg
COPY --from=mt / /
COPY entrypoint.sh /entrypoint.sh
COPY mediamtx.yml.template /mediamtx.yml.template
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
CMD ["/mediamtx.yml"]
