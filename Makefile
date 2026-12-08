.PHONY: up down logs ps test lint format import

up:      ## Build and start all services
	docker compose up -d --build

down:    ## Stop all services (data volumes are kept)
	docker compose down

logs:    ## Follow web and worker logs
	docker compose logs -f web worker

ps:      ## Show service status
	docker compose ps

test:    ## Run the test suite inside Docker
	docker compose --profile test run --rm --build test

lint:    ## Static checks (needs uv locally)
	uv run ruff check . && uv run ruff format --check .

format:  ## Auto-format (needs uv locally)
	uv run ruff format . && uv run ruff check --fix .

import:  ## Import every PDF from ./data/pdfs into the running app
	docker compose cp ./data/pdfs web:/tmp/pdfs
	docker compose exec web python manage.py import_pdfs /tmp/pdfs
