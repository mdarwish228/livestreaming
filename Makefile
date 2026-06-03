# Livestream: origins, edges, registry, controller, viewer in Docker; camera runs locally.

.PHONY: all up down restart pull camera camera-local dashboard hosts-add hosts-remove hosts-status

# Default: bring up everything in Docker (origins, edges, registry, controller, viewer).
all: up

# Build origin and edge images first (only they have build:); then start all services.
# This avoids races from multiple services tagging the same image and ensures mediamtx2/3, edge2/3 have the image locally.
up:
	docker compose build mediamtx edge1 && docker compose up -d

down:
	docker compose down

restart: down up

pull:
	docker compose pull

# Add/remove service hostnames in /etc/hosts so camera and browser can use mediamtx, registry, viewer, etc.
# Run 'make hosts-add' once (prompts for sudo); run 'make hosts-remove' to undo.
hosts-add:
	sh scripts/hosts-update.sh add

hosts-remove:
	sh scripts/hosts-update.sh remove

hosts-status:
	sh scripts/hosts-update.sh status

# Run camera WebSocket client locally. Use after: make up. Requires make hosts-add so registry, mediamtx resolve.
camera camera-local:
	cd camera && uv sync && \
	CONTROLLER_WS_URL=ws://controller:9000/ws \
	REGISTRY_URL=http://registry:8000 \
	VIDEO_INPUT=avfoundation \
	VIDEO_DEVICE="Cam Link 4K:" \
	STREAM_ID=$${STREAM_ID:-livestream} \
	uv run python app/main.py

dashboard:
	docker compose up -d --build viewer
	open "http://viewer:8080/?v=2"
