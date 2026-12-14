.PHONY: up down seed test eval pull-models

up:
	docker compose up -d --build

down:
	docker compose down

pull-models:
	docker compose exec ollama ollama pull qwen2.5:14b
	docker compose exec ollama ollama pull llama3.2-vision
	docker compose exec ollama ollama pull nomic-embed-text

seed:
	docker compose exec backend python -m seed.seed_data

test:
	cd backend && pytest -v

eval:
	cd backend && python -m tests.eval_harness
