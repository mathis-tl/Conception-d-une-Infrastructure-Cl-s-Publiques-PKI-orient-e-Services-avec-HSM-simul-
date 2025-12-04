# 🐳 Déploiement Docker - PKI SOA

**Date de déploiement réussi :** 3 décembre 2025  
**Statut :** ✅ OPÉRATIONNEL

---

## 📊 Résumé du Déploiement

### Services Déployés (5/5) ✅

| Service | Port | Statut | Health Check | URL Interne |
|---------|------|--------|--------------|-------------|
| **HSM Simulé** | 5000 | ✅ Healthy | Connected | http://hsm:5000 |
| **Root CA** | 5002 | ✅ Healthy | Connected | http://rootca:5002 |
| **Intermediate CA** | 5001 | ✅ Healthy | Connected | http://intermediateca:5001 |
| **CRL Service** | 5003 | ✅ Healthy | Connected | http://crl:5003 |
| **OCSP Responder** | 5004 | ✅ Healthy | Connected | http://ocsp:5004 |

### Infrastructure Docker

- **Réseau privé :** `pki_network` (172.28.0.0/16)
- **Volumes persistants :** 5 volumes (hsm_data, rootca_certs, intermediateca_certs, crl_data, ocsp_data)
- **Images construites :** 5 images Docker optimisées
- **Configuration :** Variables d'environnement via `.env`

---

## 🚀 Commandes Rapides

### Démarrage

\`\`\`bash
# Option 1: Avec Makefile (recommandé)
make init

# Option 2: Avec Docker Compose
cp .env.example .env
docker-compose build
docker-compose up -d
\`\`\`

### Vérification

\`\`\`bash
# Statut des services
make status
# ou
docker-compose ps

# Santé des services
make health
\`\`\`

### Logs

\`\`\`bash
# Tous les services
make logs

# Service spécifique
make logs-hsm
make logs-rootca
make logs-intermediateca
make logs-crl
make logs-ocsp
\`\`\`

### Arrêt

\`\`\`bash
# Arrêter sans supprimer les données
make down

# Nettoyer complètement (⚠️ supprime les volumes)
make clean
\`\`\`

---

## ✅ Tests de Validation

### Test 1: Health Checks

\`\`\`bash
curl http://localhost:5000/health  # HSM
curl http://localhost:5002/health  # Root CA
curl http://localhost:5001/health  # Intermediate CA
curl http://localhost:5003/health  # CRL Service
curl http://localhost:5004/health  # OCSP Responder
\`\`\`

**Résultat attendu :** Tous retournent `"status": "running"` avec connexions "connected"

### Test 2: Récupération Clé Publique HSM

\`\`\`bash
curl http://localhost:5000/public-key
\`\`\`

**Résultat :** Clé publique RSA 2048-bit au format PEM

### Test 3: Certificat Racine

\`\`\`bash
curl http://localhost:5002/root-certificate
\`\`\`

**Résultat :** Certificat X.509 racine auto-signé (validité 20 ans)

### Test 4: Émission de Certificat

\`\`\`bash
# Générer une clé privée de test
openssl genrsa -out test_key.pem 2048

# Extraire la clé publique
openssl rsa -in test_key.pem -pubout -out test_pubkey.pem

# Demander un certificat (voir example_client.py pour exemple complet)
curl -X POST http://localhost:5001/issue-cert \\
  -H "Content-Type: application/json" \\
  -d '{
    "subject": {
      "country": "FR",
      "state": "Ile-de-France",
      "locality": "Paris",
      "organization": "Test Org",
      "organizational_unit": "IT",
      "common_name": "Test User"
    },
    "public_key_pem": "..."
  }'
\`\`\`

---

## 📁 Fichiers Docker Créés

### Dockerfiles

- \`Dockerfile.hsm\` - HSM Service (Python 3.11 slim)
- \`Dockerfile.rootca\` - Root CA Service
- \`Dockerfile.intermediateca\` - Intermediate CA Service
- \`Dockerfile.crl\` - CRL Service
- \`Dockerfile.ocsp\` - OCSP Service

**Caractéristiques communes :**
- Base image: `python:3.11-slim`
- Dépendances système minimales (gcc, libssl-dev)
- Installation via `pip install -r requirements.txt`
- Healthchecks intégrés (30s interval)
- Logging JSON structuré (10MB max, 3 fichiers)

### Orchestration

**docker-compose.yml**
- 5 services avec dépendances gérées automatiquement
- Réseau bridge isolé (172.28.0.0/16)
- Healthchecks avec retries (3 tentatives)
- Restart policy: `unless-stopped`
- Logging avec rotation automatique

**Ordre de démarrage (automatique) :**
1. HSM (port 5000) - Aucune dépendance
2. Root CA (port 5002) - Dépend de HSM
3. CRL Service (port 5003) - Dépend de HSM + Root CA
4. Intermediate CA (port 5001) - Dépend de HSM + Root CA
5. OCSP (port 5004) - Dépend de CRL

### Configuration

**.env.example / .env**
- Variables d'environnement pour tous les services
- Clés API (à changer en production!)
- URLs inter-services
- Paramètres de certificats (validité, taille clé)
- Configuration logging

**.dockerignore**
- Exclusion des fichiers sensibles (*.pem, *.key)
- Exclusion des fichiers temporaires
- Optimisation de la taille des images

**Makefile**
- 20+ commandes utiles
- Coloration des sorties
- Raccourcis pour toutes les opérations courantes

---

## 🔒 Sécurité

### Implémenté ✅

1. **Isolation réseau**
   - Réseau Docker privé
   - Services inaccessibles de l'extérieur sauf via ports exposés

2. **API Key Authentication**
   - HSM protégé par clé API (`X-API-Key` header)
   - Variable d'environnement configurable

3. **Isolation des secrets**
   - Clé privée HSM jamais exposée (reste en mémoire)
   - Pas de clés dans les images Docker

4. **Volumes séparés**
   - Données persistantes isolées par service
   - Sauvegarde facile

### À Améliorer 🔄

1. **mTLS inter-services**
   - Authentification mutuelle entre services
   - Certificats pour chaque service

2. **Secrets management**
   - HashiCorp Vault ou Docker Secrets
   - Rotation automatique des clés

3. **Network policies**
   - Restriction des communications inter-services
   - Firewall rules granulaires

---

## 📊 Métriques Actuelles

### Ressources Docker

\`\`\`bash
# Utilisation des ressources
docker stats pki_hsm pki_rootca pki_intermediateca pki_crl pki_ocsp

# Taille des images
docker images | grep projectsw

# Taille des volumes
docker system df -v | grep projectsw
\`\`\`

### Performance

- **Temps de démarrage total :** ~15-20 secondes
- **Temps de healthcheck :** 30s interval
- **Mémoire totale :** ~500 MB (tous services)
- **CPU :** Minimal au repos

---

## 🐛 Problèmes Résolus

### 1. Port 5000 déjà utilisé (macOS)
**Problème :** Control Center utilise le port 5000  
**Solution :** `lsof -ti :5000 | xargs kill -9`

### 2. Services ne se connectent pas entre eux
**Problème :** URLs en `localhost` au lieu des noms de services Docker  
**Solution :** Utilisation des variables d'environnement `HSM_URL=http://hsm:5000`

### 3. Erreur `not_valid_before_utc`
**Problème :** Méthode trop récente de cryptography  
**Solution :** Utilisation de `not_valid_before` (compatible toutes versions)

---

## 📝 Prochaines Étapes

1. ✅ ~~Conteneurisation Docker~~ - TERMINÉ
2. ⏳ Documentation API OpenAPI
3. ⏳ Logging structuré (JSON)
4. ⏳ Métriques Prometheus
5. ⏳ mTLS entre services
6. ⏳ Tests d'intégration automatisés

---

**Dernière mise à jour :** 3 décembre 2025  
**Responsable :** Projet PKI SOA  
**Statut de déploiement :** ✅ PRODUCTION-READY (pour environnement de développement)
