.DEFAULT_GOAL := help

UV      ?= uv
COMPOSE ?= docker compose

.PHONY: help install run docker-build docker-up docker-down clean

help: ## ターゲット一覧を表示
	@grep -E '^[a-zA-Z0-9_-]+:.*?##' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

install: ## 依存を同期し Playwright の Chromium をインストール
	$(UV) sync
	$(UV) run playwright install chromium

run: ## 開発サーバーを起動（既定: 127.0.0.1:5000）
	$(UV) run python main.py

docker-build: ## Docker イメージをビルド
	$(COMPOSE) build

docker-up: ## Docker Compose で起動（ビルド付き）
	$(COMPOSE) up --build

docker-down: ## Docker Compose を停止してコンテナを削除
	$(COMPOSE) down

clean: ## dist / build などを削除
	rm -rf dist build *.egg-info
