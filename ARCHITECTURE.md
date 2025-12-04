# Architecture Technique - PKI SOA

**Projet :** Infrastructure à Clés Publiques Orientée Services  
**Date :** Décembre 2025  
**Version :** 1.0

---

## Table des Matières

1. [Vue d'ensemble](#1-vue-densemble)
2. [Architecture des Services](#2-architecture-des-services)
3. [Flux de Communication](#3-flux-de-communication)
4. [Modèle de Sécurité](#4-modèle-de-sécurité)
5. [Spécifications Techniques](#5-spécifications-techniques)
6. [Déploiement](#6-déploiement)

---

## 1. Vue d'ensemble

### 1.1 Objectifs du Projet

Concevoir et implémenter une PKI (Public Key Infrastructure) complète basée sur une **architecture orientée services (SOA)** permettant :

- Émission de certificats X.509 conformes aux standards
- Révocation et vérification de statut des certificats
- Isolation des opérations cryptographiques sensibles
- Scalabilité et modularité des composants

### 1.2 Principes d'Architecture

- **Séparation des responsabilités** : Chaque service a un rôle unique
- **Microservices** : Services indépendants communiquant via API REST
- **Sécurité par conception** : Isolation du HSM, authentification inter-services
- **Standards PKI** : Conformité RFC 5280 (X.509), RFC 6960 (OCSP)

---

## 2. Architecture des Services

### 2.1 Diagramme Global

```
┌─────────────────────────────────────────────────────────────────┐
│                    COUCHE PRÉSENTATION                          │
│              (Clients, Applications, Navigateurs)               │
└────────────┬──────────────┬──────────────┬─────────────────────┘
             │              │              │
             ▼              ▼              ▼
┌────────────────┐ ┌────────────────┐ ┌────────────────┐
│  Intermediate  │ │  OCSP Service  │ │  CRL Service   │
│   CA (5001)    │ │    (5004)      │ │    (5003)      │
└───────┬────────┘ └────────┬───────┘ └────────┬───────┘
        │                   │                  │
        │      ┌────────────┴──────────────────┘
        │      │
        ▼      ▼
┌─────────────────────────────────────┐
│         Root CA (5002)              │
│   (Signe Intermediate CA seulement) │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│        HSM Simulé (5000)            │
│  🔒 Clé Privée CA (isolée)          │
│  ✍️  Signature cryptographique      │
└─────────────────────────────────────┘
```

### 2.2 Description des Services

#### 🔐 HSM Simulé (Port 5000)

**Responsabilités :**
- Génération de clés RSA 2048 bits au démarrage
- Stockage sécurisé de la clé privée (en mémoire uniquement)
- Signature cryptographique (RSA-PSS + SHA-256)
- Export de la clé publique

**Sécurité :**
- Clé privée JAMAIS exposée ou écrite sur disque
- Authentification par API Key pour l'endpoint `/sign`
- Isolation du processus cryptographique

**Endpoints :**
- `GET /health` : Santé du service
- `GET /public-key` : Récupération clé publique PEM
- `POST /sign` : Signature de données (API Key requise)

---

#### 🏛️ Root CA (Port 5002)

**Responsabilités :**
- Génération du certificat racine auto-signé (20 ans de validité)
- Signature des certificats des CA intermédiaires (10 ans)
- Distribution du certificat racine (ancre de confiance)

**Caractéristiques X.509 :**
- `Basic Constraints: CA=TRUE, pathlen=1`
- `Key Usage: keyCertSign, cRLSign, digitalSignature`
- Auto-signé (Subject = Issuer)

**Endpoints :**
- `GET /health` : Santé du service
- `GET /root-certificate` : Téléchargement certificat racine
- `POST /sign-intermediate` : Signature d'une CA intermédiaire (CSR)
- `GET /intermediates` : Liste des CA intermédiaires signées

---

#### 📜 Intermediate CA (Port 5001)

**Responsabilités :**
- Émission de certificats X.509 pour utilisateurs finaux (1 an de validité)
- Validation des demandes de certificats
- Construction des certificats avec extensions appropriées
- Délégation de la signature au HSM

**Caractéristiques X.509 des certificats émis :**
- `Basic Constraints: CA=FALSE`
- `Key Usage: digitalSignature, keyEncipherment`
- `Subject Key Identifier` : Hash de la clé publique
- `Authority Key Identifier` : Référence à la CA émettrice

**Endpoints :**
- `GET /health` : Santé et connexion HSM
- `GET /ca-info` : Informations sur la CA
- `POST /issue-cert` : Émission d'un certificat
- `GET /certificates` : Liste des certificats émis

---

#### 🚫 CRL Service (Port 5003)

**Responsabilités :**
- Maintien de la liste des certificats révoqués
- Génération et signature de CRL (Certificate Revocation List)
- Publication de CRL au format PEM/DER
- API de révocation

**Format CRL :**
- Conforme RFC 5280
- Validité : 24 heures
- Extensions : CRL Number, Authority Key Identifier

**Raisons de révocation supportées :**
- `unspecified`
- `key_compromise`
- `ca_compromise`
- `affiliation_changed`
- `superseded`
- `cessation_of_operation`
- `certificate_hold`
- `privilege_withdrawn`

**Endpoints :**
- `GET /health` : Santé du service
- `POST /revoke` : Révoquer un certificat
- `GET /crl` : Télécharger la CRL (PEM ou DER)
- `GET /crl-info` : Métadonnées de la CRL
- `GET /check/<serial>` : Vérifier statut d'un certificat
- `GET /revoked` : Liste complète des révoqués

---

#### ✓ OCSP Service (Port 5004)

**Responsabilités :**
- Réponse en temps réel aux requêtes de statut de certificat
- Vérification via le service CRL
- Statistiques et monitoring

**Avantages vs CRL :**
- ✅ Réponses en temps réel
- ✅ Moins de bande passante (pas de téléchargement complet)
- ✅ Statut instantané (good, revoked, unknown)

**Statuts possibles :**
- `good` : Certificat valide et non révoqué
- `revoked` : Certificat révoqué (avec date et raison)
- `unknown` : Certificat inconnu

**Endpoints :**
- `GET /health` : Santé du service
- `POST /ocsp` : Requête OCSP (format JSON simplifié)
- `GET /ocsp?serial=<num>` : Requête OCSP en GET
- `GET /check/<serial>` : Vérification simple
- `GET /stats` : Statistiques (total, good, revoked, unknown)

---

## 3. Flux de Communication

### 3.1 Flux d'Émission de Certificat

```
┌─────────┐
│ Client  │
└────┬────┘
     │ 1. Génère paire de clés
     │
     ▼
┌──────────────────────────────────────────┐
│  POST /issue-cert                        │
│  {                                       │
│    "subject": {"cn": "user@example.com"},│
│    "public_key_pem": "-----BEGIN..."    │
│  }                                       │
└────┬─────────────────────────────────────┘
     │
     ▼
┌────────────────┐
│ Intermediate CA│
│ (Port 5001)    │
└────┬───────────┘
     │ 2. Valide la requête
     │ 3. Construit certificat X.509
     │ 4. Extrait TBS Certificate
     │
     │ 5. POST /sign (TBS Certificate)
     ▼
┌────────────────┐
│ HSM (Port 5000)│
└────┬───────────┘
     │ 6. Signe avec clé privée CA
     │ 7. Retourne signature
     │
     ▼
┌────────────────┐
│ Intermediate CA│
└────┬───────────┘
     │ 8. Assemble certificat signé
     │ 9. Enregistre dans issued_certificates[]
     │
     ▼
┌─────────┐
│ Client  │
└─────────┘
   10. Reçoit certificat PEM + métadonnées
```

### 3.2 Flux de Révocation

```
┌──────────┐
│Administrateur│
└────┬─────────┘
     │ POST /revoke
     │ {"serial_number": "123", "reason": "key_compromise"}
     ▼
┌────────────────┐
│ CRL Service    │
│ (Port 5003)    │
└────┬───────────┘
     │ 1. Ajoute à revoked_certificates[]
     │ 2. Régénère la CRL
     │ 3. Signe la CRL via HSM
     │
     ▼
┌────────────────┐
│ CRL publiée    │
└────────────────┘
```

### 3.3 Flux de Vérification OCSP

```
┌─────────┐
│ Client  │
└────┬────┘
     │ GET /ocsp?serial=123
     ▼
┌────────────────┐
│ OCSP Service   │
│ (Port 5004)    │
└────┬───────────┘
     │ 1. GET /check/123
     ▼
┌────────────────┐
│ CRL Service    │
│ (Port 5003)    │
└────┬───────────┘
     │ 2. Vérifie dans revoked_certificates[]
     │ 3. Retourne status
     ▼
┌────────────────┐
│ OCSP Service   │
└────┬───────────┘
     │ 4. Construit réponse OCSP
     │ 5. Met à jour statistiques
     ▼
┌─────────┐
│ Client  │
└─────────┘
   6. Reçoit: {"status": "good"} ou {"status": "revoked"}
```

---

## 4. Modèle de Sécurité

### 4.1 Isolation du HSM

**Principe :** La clé privée CA ne quitte JAMAIS le service HSM.

```
┌────────────────────────────────────────┐
│         HSM Simulé (Process)           │
│                                        │
│  private_key = None  ← Variable globale│
│  (Stockage en RAM uniquement)          │
│                                        │
│  ❌ JAMAIS écrit sur disque            │
│  ❌ JAMAIS exposé via API              │
│  ✅ Utilisé UNIQUEMENT pour /sign      │
└────────────────────────────────────────┘
```

### 4.2 Authentification Inter-Services

**Méthode actuelle :** API Key partagée

```python
HSM_API_KEY = "SECRET_HSM_KEY_POUR_CA"
```

**Headers requis :**
```http
POST /sign HTTP/1.1
X-API-Key: SECRET_HSM_KEY_POUR_CA
Content-Type: application/json
```

**Améliorations futures (Phase 4) :**
- mTLS (Mutual TLS) : Certificats pour chaque service
- OAuth2 / JWT : Tokens dynamiques
- RBAC (Role-Based Access Control)

### 4.3 Standards Cryptographiques

| Composant | Algorithme | Justification |
|-----------|-----------|---------------|
| Clés | RSA 2048 bits | Standard industrie, compatible |
| Signature | RSA-PSS | Plus sécurisé que PKCS#1 v1.5 |
| Hash | SHA-256 | Robuste, NIST approuvé |
| Encodage | PEM/DER | Standards X.509 |

### 4.4 Gestion des Secrets

**Secrets à protéger :**
1. Clé privée CA (HSM)
2. API Key HSM
3. (Futur) Certificats mTLS inter-services

**Stockage actuel :**
- Variables en dur (démo/développement)

**Stockage production (Phase 4) :**
- Variables d'environnement
- Vault (HashiCorp Vault, Azure Key Vault)
- Secrets Kubernetes

---

## 5. Spécifications Techniques

### 5.1 Technologies

| Composant | Technologie | Version |
|-----------|-------------|---------|
| Langage | Python | 3.8+ |
| Framework Web | Flask | 3.0.0 |
| Cryptographie | cryptography | 41.0.7 |
| HTTP Client | requests | 2.31.0 |
| Conteneurisation | Docker | (À venir) |
| Orchestration | Docker Compose | (À venir) |

### 5.2 Format des Données

#### Certificat X.509 (PEM)
```
-----BEGIN CERTIFICATE-----
MIIDXTCCAkWgAwIBAgIJAKxP...
...
-----END CERTIFICATE-----
```

#### Clé Publique (PEM)
```
-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEF...
...
-----END PUBLIC KEY-----
```

#### Requête d'Émission
```json
{
  "subject": {
    "common_name": "alice@example.com",
    "organization": "Example Corp",
    "country": "FR"
  },
  "public_key_pem": "-----BEGIN PUBLIC KEY-----...",
  "validity_days": 365
}
```

#### Réponse d'Émission
```json
{
  "certificate": "-----BEGIN CERTIFICATE-----...",
  "serial_number": "123456789",
  "not_before": "2025-12-03T10:00:00+00:00",
  "not_after": "2026-12-03T10:00:00+00:00",
  "fingerprint_sha256": "ab:cd:ef:..."
}
```

### 5.3 Ports et URLs

| Service | Port | URL Locale |
|---------|------|------------|
| HSM | 5000 | http://localhost:5000 |
| Intermediate CA | 5001 | http://localhost:5001 |
| Root CA | 5002 | http://localhost:5002 |
| CRL Service | 5003 | http://localhost:5003 |
| OCSP Service | 5004 | http://localhost:5004 |

---

## 6. Déploiement

### 6.1 Déploiement Local (Développement)

**Prérequis :**
```bash
Python 3.8+
pip install -r requirements.txt
```

**Démarrage séquentiel :**
```bash
# Terminal 1
python hsm_service.py

# Terminal 2
python root_ca.py

# Terminal 3
python intermediate_ca.py

# Terminal 4
python crl_service.py

# Terminal 5
python ocsp_service.py
```

### 6.2 Déploiement Docker (À venir - Phase 4)

**Structure :**
```
docker-compose.yml
├── hsm_service
├── root_ca
├── intermediate_ca
├── crl_service
└── ocsp_service
```

**Commande :**
```bash
docker-compose up -d
```

### 6.3 Déploiement Production (Recommandations)

**Infrastructure :**
- Kubernetes pour orchestration
- Load Balancer pour haute disponibilité
- HSM matériel réel (Thales, Gemalto)
- Base de données pour persistance (PostgreSQL)
- Vault pour gestion des secrets

**Sécurité :**
- Réseau privé pour inter-communication services
- Firewall : seuls CA et OCSP exposés publiquement
- Monitoring : Prometheus + Grafana
- Logs centralisés : ELK Stack

---

## Conclusion

Cette architecture PKI SOA fournit une base solide, modulaire et sécurisée pour la gestion de certificats X.509. Les prochaines phases incluront la conteneurisation, la sécurisation avancée (mTLS, OAuth2), et l'observabilité complète.

**Auteur :** Équipe PKI SOA  
**Date de révision :** 3 décembre 2025
