# Makefile pour PKI SOA
# Facilite les commandes Docker courantes

.PHONY: help build up down restart logs clean prune test status

# Couleurs pour l'affichage
GREEN  := \033[0;32m
YELLOW := \033[0;33m
RED    := \033[0;31m
NC     := \033[0m # No Color

help: ## Affiche l'aide
	@echo "$(GREEN)PKI SOA - Commandes disponibles:$(NC)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(YELLOW)%-15s$(NC) %s\n", $$1, $$2}'

build: ## Construire toutes les images Docker
	@echo "$(GREEN)Construction des images Docker...$(NC)"
	docker-compose build

up: ## Démarrer tous les services
	@echo "$(GREEN)Démarrage des services PKI...$(NC)"
	docker-compose up -d
	@echo "$(GREEN)✓ Services démarrés!$(NC)"
	@make status

down: ## Arrêter tous les services
	@echo "$(YELLOW)Arrêt des services PKI...$(NC)"
	docker-compose down
	@echo "$(GREEN)✓ Services arrêtés!$(NC)"

restart: ## Redémarrer tous les services
	@echo "$(YELLOW)Redémarrage des services PKI...$(NC)"
	docker-compose restart
	@echo "$(GREEN)✓ Services redémarrés!$(NC)"

logs: ## Afficher les logs de tous les services
	docker-compose logs -f

logs-hsm: ## Afficher les logs du HSM
	docker-compose logs -f hsm

logs-rootca: ## Afficher les logs du Root CA
	docker-compose logs -f rootca

logs-intermediateca: ## Afficher les logs de l'Intermediate CA
	docker-compose logs -f intermediateca

logs-crl: ## Afficher les logs du CRL Service
	docker-compose logs -f crl

logs-ocsp: ## Afficher les logs de l'OCSP Service
	docker-compose logs -f ocsp

status: ## Afficher le statut des services
	@echo "$(GREEN)Statut des services PKI:$(NC)"
	@docker-compose ps

health: ## Vérifier la santé de tous les services
	@echo "$(GREEN)Vérification de la santé des services...$(NC)"
	@curl -s http://localhost:5000/health | python -m json.tool || echo "$(RED)✗ HSM$(NC)"
	@curl -s http://localhost:5002/health | python -m json.tool || echo "$(RED)✗ Root CA$(NC)"
	@curl -s http://localhost:5001/health | python -m json.tool || echo "$(RED)✗ Intermediate CA$(NC)"
	@curl -s http://localhost:5003/health | python -m json.tool || echo "$(RED)✗ CRL Service$(NC)"
	@curl -s http://localhost:5004/health | python -m json.tool || echo "$(RED)✗ OCSP Service$(NC)"

clean: ## Nettoyer les conteneurs, volumes et réseaux
	@echo "$(RED)Nettoyage complet...$(NC)"
	docker-compose down -v --remove-orphans
	@echo "$(GREEN)✓ Nettoyage terminé!$(NC)"

prune: ## Nettoyer toutes les ressources Docker inutilisées
	@echo "$(RED)Nettoyage des ressources Docker inutilisées...$(NC)"
	docker system prune -af --volumes
	@echo "$(GREEN)✓ Nettoyage terminé!$(NC)"

rebuild: ## Reconstruire et redémarrer tous les services
	@echo "$(YELLOW)Reconstruction complète...$(NC)"
	docker-compose down
	docker-compose build --no-cache
	docker-compose up -d
	@echo "$(GREEN)✓ Reconstruction terminée!$(NC)"

shell-hsm: ## Ouvrir un shell dans le conteneur HSM
	docker-compose exec hsm /bin/bash

shell-rootca: ## Ouvrir un shell dans le conteneur Root CA
	docker-compose exec rootca /bin/bash

shell-intermediateca: ## Ouvrir un shell dans le conteneur Intermediate CA
	docker-compose exec intermediateca /bin/bash

shell-crl: ## Ouvrir un shell dans le conteneur CRL
	docker-compose exec crl /bin/bash

shell-ocsp: ## Ouvrir un shell dans le conteneur OCSP
	docker-compose exec ocsp /bin/bash

test: ## Exécuter les tests (à implémenter)
	@echo "$(YELLOW)Exécution des tests...$(NC)"
	python test_hsm.py
	python test_ca.py
	python test_issue_cert.py
	@echo "$(GREEN)✓ Tests terminés!$(NC)"

init: ## Initialiser l'environnement (première utilisation)
	@echo "$(GREEN)Initialisation de l'environnement PKI...$(NC)"
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo "$(GREEN)✓ Fichier .env créé (personnalisez-le!)$(NC)"; \
	else \
		echo "$(YELLOW)⚠ Fichier .env existe déjà$(NC)"; \
	fi
	@make build
	@make up
	@echo "$(GREEN)✓ Initialisation terminée!$(NC)"

info: ## Afficher les informations du système
	@echo "$(GREEN)Informations Docker:$(NC)"
	@docker --version
	@docker-compose --version
	@echo ""
	@echo "$(GREEN)Espace disque Docker:$(NC)"
	@docker system df
	@echo ""
	@echo "$(GREEN)Images PKI:$(NC)"
	@docker images | grep pki || echo "Aucune image PKI trouvée"
	@echo ""
	@echo "$(GREEN)Volumes PKI:$(NC)"
	@docker volume ls | grep pki || echo "Aucun volume PKI trouvé"

demo: ## Exécuter une démonstration complète
	@echo "$(GREEN)Démonstration PKI SOA$(NC)"
	@echo "$(YELLOW)1. Vérification de la santé des services...$(NC)"
	@make health
	@echo ""
	@echo "$(YELLOW)2. Récupération de la clé publique du HSM...$(NC)"
	@curl -s http://localhost:5000/public-key | python -m json.tool
	@echo ""
	@echo "$(YELLOW)3. Récupération du certificat racine...$(NC)"
	@curl -s http://localhost:5002/root-certificate | python -m json.tool
	@echo ""
	@echo "$(GREEN)✓ Démonstration terminée!$(NC)"

api-docs: ## Ouvrir la documentation API (Swagger UI)
	@echo "$(GREEN)Démarrage de la documentation API...$(NC)"
	@cd openapi && python3 -m http.server 8080 > /dev/null 2>&1 & echo $$! > /tmp/swagger-server.pid
	@sleep 2
	@open http://localhost:8080/index.html
	@echo "$(GREEN)✓ Documentation API ouverte dans le navigateur!$(NC)"
	@echo "$(YELLOW)Pour arrêter le serveur : make stop-api-docs$(NC)"

stop-api-docs: ## Arrêter le serveur de documentation API
	@if [ -f /tmp/swagger-server.pid ]; then \
		kill $$(cat /tmp/swagger-server.pid) 2>/dev/null || true; \
		rm /tmp/swagger-server.pid; \
		echo "$(GREEN)✓ Serveur de documentation arrêté!$(NC)"; \
	else \
		echo "$(YELLOW)Aucun serveur en cours d'exécution$(NC)"; \
	fi
