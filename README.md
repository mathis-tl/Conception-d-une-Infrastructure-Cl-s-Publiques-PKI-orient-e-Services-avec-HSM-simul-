Conception d’une Infrastructure à Clés Publiques (PKI) orientée Services avec HSM simulé

Ce projet fournit une PKI distribuée composée de microservices : HSM simulé, Root CA, Intermediate CA, CRL et OCSP. Chaque service expose des API REST documentées et peut être exécuté en conteneurs via Docker. Le HSM simulé gère la génération et la signature des clés sans exposer les secrets.

Pour une démonstration rapide : lancez `./demo_video.sh`, puis démarrez l'interface Swagger en servant le dossier `openapi/` (ex. `cd openapi && python3 -m http.server 8080`) et ouvrez http://localhost:8080.

Les clés privées restent dans le HSM simulé. Utilisez Git pour versionner vos modifications et poussez vers votre dépôt distant GitHub.
# PKI SOA - Infrastructure à Clés Publiques Distribuée

Ce projet implémente une PKI complète avec architecture orientée services (SOA).

## 🏗️ Architecture des Services

### 1. HSM Simulé (Port 5000) 🔐
Service qui détient la clé privée CA en mémoire et fournit la signature sécurisée.

### 2. Root CA (Port 5002) 🏛️
Autorité de certification racine qui génère le certificat auto-signé et signe les CA intermédiaires.

### 3. Intermediate CA (Port 5001) 📜
Service qui émet des certificats X.509 pour les utilisateurs finaux.

### 4. CRL Service (Port 5003) 🚫
Service de gestion de la liste des certificats révoqués (Certificate Revocation List).

### 5. OCSP Service (Port 5004) ✓
Répondeur OCSP pour vérification en temps réel du statut des certificats.

---

## 📦 Installation des dépendances

```bash
pip install -r requirements.txt
```

---

## 🚀 Démarrage des services

### Option A : Démarrage Manuel (5 terminaux)

**Terminal 1 - HSM:**
```bash
python hsm_service.py
```

**Terminal 2 - Root CA:**
```bash
python root_ca.py
```

**Terminal 3 - Intermediate CA:**
```bash
python intermediate_ca.py
```

**Terminal 4 - CRL Service:**
```bash
python crl_service.py
```

**Terminal 5 - OCSP Service:**
```bash
python ocsp_service.py
```

### Option B : Tests automatisés

**Tester le HSM:**
```bash
python test_hsm.py
```

**Tester la CA:**
```bash
python test_ca.py
```

**Tester l'émission de certificats:**
```bash
python test_issue_cert.py
```

---

## 📡 Endpoints des Services

### HSM (Port 5000)
- **GET /health** : Vérifier l'état du service
- **GET /public-key** : Récupérer la clé publique au format PEM
- **POST /sign** : Signature de données (authentification API Key requise)

### Root CA (Port 5002)
- **GET /health** : Vérifier l'état du service
- **GET /root-certificate** : Télécharger le certificat racine
- **POST /sign-intermediate** : Signer une CA intermédiaire
- **GET /intermediates** : Liste des CA intermédiaires signées

### Intermediate CA (Port 5001)
- **GET /health** : Vérifier l'état du service et connexion HSM
- **GET /ca-info** : Informations sur la CA (sujet, clé publique)
- **POST /issue-cert** : Émettre un certificat X.509
- **GET /certificates** : Liste de tous les certificats émis

### CRL Service (Port 5003)
- **GET /health** : Vérifier l'état du service
- **POST /revoke** : Révoquer un certificat
- **GET /crl** : Télécharger la CRL (PEM ou DER)
- **GET /crl-info** : Informations sur la CRL
- **GET /check/<serial>** : Vérifier si un certificat est révoqué
- **GET /revoked** : Liste tous les certificats révoqués

### OCSP Service (Port 5004)
- **GET /health** : Vérifier l'état du service
- **POST /ocsp** : Requête OCSP (format JSON)
- **GET /ocsp?serial=<num>** : Requête OCSP (GET)
- **GET /check/<serial>** : Vérification simple de statut
- **GET /stats** : Statistiques du service

---

## Tests HSM

---

## Tests HSM

### 1. Vérifier l'état du service
```bash
curl http://localhost:5000/health
```

### 2. Récupérer la clé publique
```bash
curl http://localhost:5000/public-key
```

### 3. Signer des données (avec API Key)
```bash
# Créer des données de test encodées en base64
DATA_B64=$(echo -n "Hello PKI World" | base64)

# Envoyer la requête de signature avec l'API Key
curl -X POST http://localhost:5000/sign \
  -H "Content-Type: application/json" \
  -H "X-API-Key: SECRET_HSM_KEY_POUR_CA" \
  -d "{\"data\": \"$DATA_B64\"}"
```

### 4. Test d'erreur : API Key invalide
```bash
curl -X POST http://localhost:5000/sign \
  -H "Content-Type: application/json" \
  -H "X-API-Key: WRONG_KEY" \
  -d "{\"data\": \"SGVsbG8gUEtJIFdvcmxk\"}"
```

---

## Tests CA

### 1. Vérifier l'état de la CA
```bash
curl http://localhost:5001/health
```

### 2. Obtenir les informations de la CA
```bash
curl http://localhost:5001/ca-info
```

### 3. Émettre un certificat X.509
```bash
# D'abord, générer une clé publique utilisateur (exemple avec OpenSSL)
openssl genrsa -out user_key.pem 2048
openssl rsa -in user_key.pem -pubout -out user_public.pem

# Lire la clé publique
PUBLIC_KEY=$(cat user_public.pem | sed 's/$/\\n/' | tr -d '\n')

# Demander un certificat
curl -X POST http://localhost:5001/issue-cert \
  -H "Content-Type: application/json" \
  -d '{
    "subject": {
      "common_name": "alice@example.com",
      "organization": "Example Corp",
      "country": "FR",
      "state": "Ile-de-France",
      "locality": "Paris"
    },
    "public_key_pem": "'"$PUBLIC_KEY"'",
    "validity_days": 365
  }'
```

### 4. Lister les certificats émis
```bash
curl http://localhost:5001/certificates
```

---

## 🏗️ Architecture

```
                          PKI SOA - ARCHITECTURE COMPLÈTE
                          
┌──────────────────────────────────────────────────────────────────────┐
│                         COUCHE SÉCURITÉ                              │
│                    HSM Simulé (Port 5000)                            │
│          🔒 Clé Privée CA (isolée en mémoire RAM)                    │
│          📝 Signature RSA-PSS + SHA-256                              │
└────────────────────────┬─────────────────────────────────────────────┘
                         │ API Key sécurisée
            ┌────────────┼────────────┐
            │            │            │
            ▼            ▼            ▼
┌──────────────┐ ┌─────────────┐ ┌──────────────┐
│   Root CA    │ │Intermediate │ │ CRL Service  │
│ (Port 5002)  │ │CA (Port5001)│ │ (Port 5003)  │
│              │ │             │ │              │
│ • Cert       │ │ • Émet      │ │ • Révoque    │
│   auto-signé │ │   certificats│ │   certificats│
│ • Signe      │ │   X.509      │ │ • Génère CRL │
│   Int. CA    │ │ • Valide CSR │ │ • Publie CRL │
└──────────────┘ └─────────────┘ └──────┬───────┘
                         │                │
                         │                │ Vérifie révocations
                         │                │
                         │        ┌───────▼────────┐
                         │        │ OCSP Service   │
                         │        │ (Port 5004)    │
                         │        │                │
                         │        │ • Vérif. temps │
                         │        │   réel statut  │
                         └────────│ • Stats OCSP   │
                                  └────────────────┘

┌──────────────────────────────────────────────────────────────────────┐
│                         CLIENTS / APPLICATIONS                        │
│  📱 Navigateurs  💼 Applications  🖥️  Serveurs  🔐 IoT Devices      │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Sécurité

- **API Key** : L'endpoint `/sign` requiert l'en-tête `X-API-Key: SECRET_HSM_KEY_POUR_CA`
- **Isolation** : La clé privée reste en mémoire et n'est jamais exposée
- **Algorithme** : RSA-PSS avec SHA-256 (standard industriel)
- **Séparation des responsabilités** : Le HSM signe, la CA construit les certificats
