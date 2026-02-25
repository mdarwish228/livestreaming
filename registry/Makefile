# Registry — run locally for testing

REGISTRY_URL ?= http://localhost:8000

.PHONY: up down logs build shell clear help

build:
	docker compose build registry

up: build
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f registry

shell:
	docker compose run --rm registry sh

clear:
	curl -s -X POST $(REGISTRY_URL)/clear

help:
	@echo "  make up     Start MongoDB + registry (builds image)"
	@echo "  make down   Stop containers"
	@echo "  make logs   Follow registry logs"
	@echo "  make build  Rebuild registry image only"
	@echo "  make shell  Shell into registry container"
	@echo "  make clear  Clear all registry data (edges, origins, streams)"
	@echo "  API: http://localhost:8000   Docs: http://localhost:8000/docs"
