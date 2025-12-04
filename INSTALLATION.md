# 📦 Guide d'Installation - PKI SOA

Ce guide vous accompagne dans l'installation et le déploiement de l'infrastructure PKI SOA.

---

## 📋 Prérequis

### Logiciels requis

| Logiciel | Version minimale | Installation |
|----------|------------------|--------------|
| **Docker** | 20.10+ | [docker.com/get-docker](https://www.docker.com/get-docker) |
| **Docker Compose** | 2.0+ | Inclus avec Docker Desktop |
| **Python** | 3.11+ | [python.org](https://www.python.org/downloads/) (pour tests locaux) |
| **Git** | 2.30+ | [git-scm.com](https://git-scm.com/downloads) |
| **Make** | 4.0+ | Pré-installé sur macOS/Linux |

### Vérification des prérequis

```bash
# Vérifier Docker
docker --version
# Attendu: Docker version 20.10.0 ou supérieur

# Vérifier Docker Compose
docker-compose --version
# Attendu: Docker Compose version 2.0.0 ou supérieur

# Vérifier Python (optionnel pour tests locaux)
python3 --version
# Attendu: Python 3.11.0 ou supérieur

# Vérifier Make
make --version
# Attendu: GNU Make 4.0 ou supérieur
```

### Configuration système minimale

- **RAM** : 4 GB minimum (8 GB recommandé)
- **Disque** : 2 GB d'espace libre
- **CPU** : 2 cœurs minimum
- **OS** : macOS, Linux, ou Windows avec WSL2

---

## 🚀 Installation rapide (Docker)

### Option 1 : Utilisation du Makefile (Recommandé)

```bash
# 1. Cloner le dépôt
git clone <url-du-repo>
cd project-sw

# 2. Initialiser l'environnement
make init
# Cette commande :
# - Crée le fichier .env
# - Construit toutes les images Docker
# - Démarre tous les services

# 3. Vérifier le statut
make status

# 4. Vérifier la santé des services
make health
```

### Option 2 : Utilisation de Docker Compose

```bash
# 1. Cloner le dépôt
git clone <url-du-repo>
cd project-sw

# 2. Créer le fichier .env
cp .env.example .env

# 3. (Optionnel) Personnaliser .env
nano .env  # ou vim, code, etc.

# 4. Construire les images
docker-compose build

# 5. Démarrer les services
docker-compose up -d

# 6. Vérifier les services
docker-compose ps
```

---

## 🔧 Installation locale (sans Docker)

### 1. Installation des dépendances Python

```bash
# Créer un environnement virtuel
python3 -m venv venv

# Activer l'environnement virtuel
# Sur macOS/Linux:
source venv/bin/activate
# Sur Windows:
venv\Scripts\activate

# Installer les dépendances
pip install -r requirements.txt
```

### 2. Configuration des variables d'environnement

```bash
# Créer le fichier .env
cp .env.example .env

# Éditer les URLs pour localhost
nano .env
```

**Modifications nécessaires dans `.env` :**
```bash
HSM_URL=http://localhost:5000
ROOT_CA_URL=http://localhost:5002
INTERMEDIATE_CA_URL=http://localhost:5001
CRL_URL=http://localhost:5003
OCSP_URL=http://localhost:5004
```

### 3. Démarrage des services

**Option A : Utiliser le script d'orchestration**
```bash
python start_all_services.py
```

**Option B : Démarrage manuel (5 terminaux)**

Terminal 1 - HSM :
```bash
python hsm_service.py
```

Terminal 2 - Root CA :
```bash
python root_ca.py
```

Terminal 3 - Intermediate CA :
```bash
python intermediate_ca.py
```

Terminal 4 - CRL Service :
```bash
python crl_service.py
```

Terminal 5 - OCSP Service :
```bash
python ocsp_service.py
```

---

## ✅ Vérification de l'installation

### 1. Vérification des services (Docker)

```bash
# Afficher le statut de tous les conteneurs
docker-compose ps

# Attendu : 5 services "Up" et "healthy"
# NAME                STATUS
# pki_hsm             Up (healthy)
# pki_rootca          Up (healthy)
# pki_intermediateca  Up (healthy)
# pki_crl             Up (healthy)
# pki_ocsp            Up (healthy)
```

### 2. Tests de santé des endpoints

```bash
# HSM Service (Port 5000)
curl http://localhost:5000/health
# Attendu: {"status": "healthy", "service": "HSM Simulé"}

# Root CA (Port 5002)
curl http://localhost:5002/health
# Attendu: {"status": "healthy", "service": "Root CA"}

# Intermediate CA (Port 5001)
curl http://localhost:5001/health
# Attendu: {"status": "healthy", "service": "Intermediate CA"}

# CRL Service (Port 5003)
curl http://localhost:5003/health
# Attendu: {"status": "healthy", "service": "CRL Service"}

# OCSP Service (Port 5004)
curl http://localhost:5004/health
# Attendu: {"status": "healthy", "service": "OCSP Service"}
```

### 3. Tests fonctionnels

```bash
# Récupérer la clé publique du HSM
curl http://localhost:5000/public-key

# Récupérer le certificat racine
curl http://localhost:5002/root-certificate

# Lister les certificats émis
curl http://localhost:5001/certificates
```

### 4. Exécuter les tests automatisés

**Avec Docker :**
```bash
# Exécuter tous les tests
make test
```

**Sans Docker :**
```bash
# Tests HSM
python test_hsm.py

# Tests CA
python test_ca.py

# Tests émission de certificats
python test_issue_cert.py
```

---

## 🎯 Premiers pas

### Scénario 1 : Émettre votre premier certificat

```bash
# Exécuter l'exemple client
python example_client.py

# Résultat attendu :
# - Génération d'une clé privée (client_private_key.pem)
# - Demande de certificat au CA
# - Sauvegarde du certificat (client_certificate.pem)
# - Sauvegarde de la chaîne complète (client_bundle.pem)
```

### Scénario 2 : Révoquer un certificat

```bash
# Révoquer un certificat (remplacer SERIAL_NUMBER)
curl -X POST http://localhost:5003/revoke \
  -H "Content-Type: application/json" \
  -d '{
    "serial_number": "123456789",
    "reason": "key_compromise",
    "common_name": "Test User"
  }'

# Vérifier le statut via OCSP
curl http://localhost:5004/check/123456789
```

### Scénario 3 : Vérifier la révocation

```bash
# Télécharger la CRL
curl http://localhost:5003/crl > current.crl

# Vérifier un certificat spécifique
curl http://localhost:5003/check/123456789
```

---

## 🔒 Sécurisation (Production)

### 1. Changer la clé API

```bash
# Générer une clé aléatoire forte
openssl rand -hex 32

# Modifier .env
API_KEY=<votre-nouvelle-clé>

# Redémarrer les services
docker-compose restart
```

### 2. Activer HTTPS (avec certificats auto-signés)

```bash
# Générer un certificat SSL pour les endpoints
openssl req -x509 -newkey rsa:4096 -nodes \
  -keyout ssl_key.pem -out ssl_cert.pem -days 365 \
  -subj "/CN=pki-local"

# Configurer Flask pour utiliser SSL (modifier chaque service)
# app.run(host='0.0.0.0', port=5000, ssl_context=('ssl_cert.pem', 'ssl_key.pem'))
```

### 3. Configurer un reverse proxy (Nginx)

Créer `nginx.conf` :
```nginx
server {
    listen 443 ssl;
    server_name pki.example.com;

    ssl_certificate /etc/ssl/certs/pki.crt;
    ssl_certificate_key /etc/ssl/private/pki.key;

    location /hsm/ {
        proxy_pass http://hsm:5000/;
    }

    location /rootca/ {
        proxy_pass http://rootca:5002/;
    }

    # ... autres services
}
```

---

## 🐛 Dépannage

### Problème : Les services ne démarrent pas

**Solution 1 : Vérifier les ports**
```bash
# Vérifier si les ports sont déjà utilisés
lsof -i :5000
lsof -i :5001
lsof -i :5002
lsof -i :5003
lsof -i :5004

# Tuer les processus si nécessaire
kill -9 <PID>
```

**Solution 2 : Vérifier les logs Docker**
```bash
# Logs de tous les services
docker-compose logs

# Logs d'un service spécifique
docker-compose logs hsm
```

**Solution 3 : Reconstruire les images**
```bash
make rebuild
# ou
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

### Problème : Erreurs de dépendances Python

**Solution : Réinstaller les dépendances**
```bash
# Avec Docker
docker-compose build --no-cache

# Sans Docker
pip install --force-reinstall -r requirements.txt
```

### Problème : Erreurs de connexion entre services

**Solution : Vérifier le réseau Docker**
```bash
# Inspecter le réseau PKI
docker network inspect project-sw_pki_network

# Vérifier la connectivité
docker-compose exec intermediateca ping hsm
```

### Problème : Healthcheck échoue

**Solution : Attendre le démarrage complet**
```bash
# Les services ont besoin de temps pour démarrer
# Attendre 30-60 secondes après docker-compose up

# Vérifier le statut
docker-compose ps

# Relancer un service spécifique
docker-compose restart hsm
```

---

## 📊 Commandes utiles

### Gestion Docker avec Makefile

```bash
make help           # Afficher toutes les commandes disponibles
make build          # Construire les images
make up             # Démarrer les services
make down           # Arrêter les services
make restart        # Redémarrer les services
make logs           # Afficher les logs en temps réel
make status         # Afficher le statut des services
make health         # Vérifier la santé des services
make clean          # Nettoyer complètement (⚠️ supprime les volumes)
make rebuild        # Reconstruire de zéro
make demo           # Exécuter une démonstration
```

### Accès aux conteneurs

```bash
# Ouvrir un shell dans un conteneur
make shell-hsm
make shell-rootca
make shell-intermediateca
make shell-crl
make shell-ocsp

# Ou directement avec Docker
docker-compose exec hsm /bin/bash
```

### Gestion des logs

```bash
# Logs d'un service spécifique
make logs-hsm
make logs-rootca

# Logs avec horodatage
docker-compose logs -f -t hsm

# Dernières 100 lignes
docker-compose logs --tail=100 hsm
```

### Gestion des volumes

```bash
# Lister les volumes
docker volume ls | grep pki

# Inspecter un volume
docker volume inspect project-sw_rootca_certs

# Sauvegarder un volume
docker run --rm -v project-sw_rootca_certs:/data \
  -v $(pwd):/backup alpine tar czf /backup/rootca_backup.tar.gz /data
```

---

## 🔄 Mise à jour

### Mise à jour du code

```bash
# Récupérer les dernières modifications
git pull origin main

# Reconstruire et redémarrer
make rebuild

# Ou manuellement
docker-compose down
docker-compose build
docker-compose up -d
```

### Migration des données

```bash
# Sauvegarder les volumes avant mise à jour
docker run --rm -v project-sw_rootca_certs:/data \
  -v $(pwd)/backups:/backup alpine tar czf /backup/backup-$(date +%Y%m%d).tar.gz /data

# Restaurer après mise à jour si nécessaire
docker run --rm -v project-sw_rootca_certs:/data \
  -v $(pwd)/backups:/backup alpine tar xzf /backup/backup-20231203.tar.gz -C /
```

---

## 📚 Ressources supplémentaires

- **Architecture** : Voir [ARCHITECTURE.md](ARCHITECTURE.md)
- **Roadmap** : Voir [ROADMAP.md](ROADMAP.md)
- **README** : Voir [README.md](README.md)
- **Documentation Docker** : [docs.docker.com](https://docs.docker.com)
- **Documentation Flask** : [flask.palletsprojects.com](https://flask.palletsprojects.com)

---

## 🆘 Support

En cas de problème :

1. Consulter la section [Dépannage](#-dépannage)
2. Vérifier les logs : `make logs`
3. Vérifier la santé : `make health`
4. Consulter ARCHITECTURE.md pour comprendre les flux
5. Reconstruire de zéro : `make clean && make init`

---

**Dernière mise à jour :** 3 décembre 2025  
**Version :** 1.0
