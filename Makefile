.PHONY: wp-up wp-setup wp-down wp-reset wp-shell

wp-up: ## Start WordPress + MariaDB and set up the site
	docker compose up -d
	./scripts/setup-wordpress.sh

wp-setup: ## Re-run site setup (idempotent; rotates the app password)
	./scripts/setup-wordpress.sh

wp-down: ## Stop containers, keep data
	docker compose down

wp-reset: ## Stop containers and delete all WordPress data
	docker compose down -v

wp-shell: ## Shell into the WordPress container
	docker compose exec wordpress bash
