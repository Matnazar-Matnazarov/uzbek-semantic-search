# Uzbek semantic search: everyday commands. Run "make" to see the list.
#
#   make up                           local:      http://localhost:8000
#   make prod                         production: Caddy on port 80 (any host/IP)
#   make prod DOMAIN=search.example.uz  production: Caddy with automatic HTTPS

SHELL := /bin/sh
COMPOSE ?= docker compose
PDF_DIR ?= ./data/pdfs
S ?= web worker
TS := $(shell date +%Y%m%d-%H%M%S)

.DEFAULT_GOAL := help
.PHONY: help init init-prod up prod down restart build logs ps status import evaluate \
        test lint format shell dbshell backup update clean

help: ## Buyruqlar ro'yxati
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

init: ## .env yaratish (lokal rejim, maxfiy kalitlar avtomatik)
	@sh scripts/configure_env.sh local

init-prod: ## .env ni production uchun sozlash (DOMAIN=... bo'lsa HTTPS)
	@sh scripts/configure_env.sh prod "$(DOMAIN)"

up: init ## Lokal ishga tushirish (build + migratsiya + model)
	$(COMPOSE) up -d --build --remove-orphans
	@sh scripts/wait_healthy.sh

prod: init-prod ## Production: Caddy + ilova (make prod DOMAIN=search.example.uz)
	$(COMPOSE) up -d --build --remove-orphans
	@sh scripts/wait_healthy.sh

down: ## To'xtatish (baza, PDF va model saqlanib qoladi)
	$(COMPOSE) down --remove-orphans

restart: ## web va worker ni qayta ishga tushirish
	$(COMPOSE) restart web worker

build: ## Docker image'ni qayta yig'ish
	$(COMPOSE) build setup

logs: ## Loglarni kuzatish (make logs S=worker)
	$(COMPOSE) logs -f --tail 100 $(S)

ps: ## Servislar holati
	$(COMPOSE) ps -a

status: ps

import: ## Papkadagi barcha PDF'larni import qilish (make import PDF_DIR=./data/pdfs)
	@test -d "$(PDF_DIR)" || { echo "Papka topilmadi: $(PDF_DIR)"; exit 1; }
	$(COMPOSE) exec -T web rm -rf /tmp/import-pdfs
	$(COMPOSE) cp "$(PDF_DIR)/." web:/tmp/import-pdfs
	$(COMPOSE) exec -T web python manage.py import_pdfs /tmp/import-pdfs
	$(COMPOSE) exec -T web rm -rf /tmp/import-pdfs

evaluate: ## Qidiruv sifatini baholash (docs/evaluation/queries.txt)
	$(COMPOSE) exec -T web python manage.py evaluate_search docs/evaluation/queries.txt \
		--top 10 --gold docs/evaluation/gold.json

test: ## Testlarni Docker ichida ishga tushirish
	$(COMPOSE) --profile test run --rm --build test

lint: ## Ruff tekshiruvi (lokal uv kerak)
	uv run ruff check . && uv run ruff format --check .

format: ## Kodni formatlash (lokal uv kerak)
	uv run ruff format . && uv run ruff check --fix .

shell: ## Django shell
	$(COMPOSE) exec web python manage.py shell

dbshell: ## PostgreSQL konsoli (psql)
	$(COMPOSE) exec db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

backup: ## Baza va PDF fayllar zaxira nusxasi: ./backups/
	@mkdir -p backups
	$(COMPOSE) exec -T db sh -c 'pg_dump -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" --format=custom' \
		> backups/db-$(TS).dump
	$(COMPOSE) exec -T web tar -C /data -czf - media > backups/media-$(TS).tar.gz
	@ls -lh backups/db-$(TS).dump backups/media-$(TS).tar.gz

update: ## git pull + qayta build (joriy rejim saqlanadi)
	git pull --ff-only
	$(COMPOSE) up -d --build --remove-orphans
	@sh scripts/wait_healthy.sh

clean: ## DIQQAT: konteynerlar va BARCHA ma'lumotlarni o'chirish
	@printf "Baza, yuklangan PDF'lar va model keshi butunlay o'chiriladi. Davom etilsinmi? [y/N] "; \
		read answer; [ "$$answer" = "y" ] || { echo "Bekor qilindi."; exit 1; }
	$(COMPOSE) --profile test down -v --remove-orphans
