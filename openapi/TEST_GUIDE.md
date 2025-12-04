# Guide de Test API - PKI SOA

Ce guide vous aide à tester interactivement les 5 services de la PKI via Swagger UI.

## 🚀 Accès à la Documentation Interactive

```bash
# Démarrer le serveur de documentation
make api-docs

# Ou manuellement :
cd openapi
python3 -m http.server 8080
open http://localhost:8080/index.html
```

## ✅ Tests Recommandés

### 1. HSM Service (Port 5000)

#### Test de Santé
```
GET /health
```
**Attendu :** `status: "running"`, `keys_initialized: true`

#### Récupérer la Clé Publique
```
GET /public-key
```
**Attendu :** Clé RSA 2048-bit au format PEM

#### Signer des Données
```
POST /sign
Headers:
  X-API-Key: SECRET_HSM_KEY_POUR_CA

Body:
{
  "data": "SGVsbG8gV29ybGQ="
}
```
**Attendu :** Signature Base64 + métadonnées

---

### 2. Root CA (Port 5002)

#### Générer le Certificat Racine
```
GET /root-certificate
```
**Attendu :** Certificat auto-signé, validité 20 ans

#### Informations CA
```
GET /info
```
**Attendu :** Subject DN, validité, nombre d'intermédiaires signés

#### Signer un Certificat Intermédiaire
```
POST /sign-intermediate
Body:
{
  "public_key_pem": "<clé publique PEM>",
  "subject": {
    "country": "FR",
    "state": "Ile-de-France",
    "locality": "Paris",
    "organization": "Intermediate CA",
    "organizational_unit": "IT Security",
    "common_name": "Intermediate CA 1"
  },
  "validity_years": 10
}
```
**Attendu :** Certificat intermédiaire signé par la Root CA

---

### 3. Intermediate CA (Port 5001)

#### Informations CA
```
GET /ca-info
```
**Attendu :** Status, subject DN, connexion HSM

#### Émettre un Certificat Utilisateur
```
POST /issue-cert
Body:
{
  "subject": {
    "country": "FR",
    "state": "Ile-de-France",
    "locality": "Paris",
    "organization": "Example Corp",
    "organizational_unit": "Engineering",
    "common_name": "alice@example.com"
  },
  "public_key_pem": "<clé publique PEM>",
  "validity_days": 365
}
```
**Attendu :** Certificat X.509 signé, validité 1 an max

#### Lister les Certificats Émis
```
GET /certificates?limit=10&offset=0
```
**Attendu :** Liste paginée des certificats émis

---

### 4. CRL Service (Port 5003)

#### Télécharger la CRL
```
GET /crl?format=pem
```
**Attendu :** CRL au format PEM (ou `format=der` pour binaire)

#### Révoquer un Certificat
```
POST /revoke
Body:
{
  "serial_number": "123456789",
  "reason": "key_compromise",
  "common_name": "alice@example.com"
}
```
**Motifs valides (RFC 5280) :**
- `unspecified`
- `key_compromise` ⚠️
- `ca_compromise` ⚠️⚠️
- `affiliation_changed`
- `superseded`
- `cessation_of_operation`
- `certificate_hold` (suspension temporaire)
- `remove_from_crl` (annuler suspension)
- `privilege_withdrawn`

#### Vérifier le Statut de Révocation
```
GET /check/123456789
```
**Attendu :** `status: "revoked"` si révoqué, sinon `"valid"`

#### Statistiques CRL
```
GET /stats
```
**Attendu :** Nombre total de révocations, répartition par motif

---

### 5. OCSP Service (Port 5004)

#### Vérifier un Certificat (Simple)
```
GET /check/123456789
```
**Attendu :** Statut `good`, `revoked` ou `unknown`

#### Requête OCSP Standard (POST)
```
POST /ocsp
Body:
{
  "serial_number": "123456789",
  "issuer_name_hash": "<hash>",
  "issuer_key_hash": "<hash>"
}
```
**Attendu :** Réponse OCSP signée conforme RFC 6960

#### Statistiques OCSP
```
GET /stats
```
**Attendu :** Compteurs `requests_good`, `requests_revoked`, `requests_unknown`

---

## 🔗 Scénario de Test Complet

### Cycle de Vie d'un Certificat

1. **Génération de Clés (HSM)**
   ```
   GET /public-key  # HSM Service
   ```

2. **Création du Certificat Racine**
   ```
   GET /root-certificate  # Root CA
   ```

3. **Signature d'un Certificat Intermédiaire**
   ```
   POST /sign-intermediate  # Root CA
   Body: { public_key_pem: "...", subject: {...}, validity_years: 10 }
   ```

4. **Émission d'un Certificat Utilisateur**
   ```
   POST /issue-cert  # Intermediate CA
   Body: { subject: {...}, public_key_pem: "...", validity_days: 365 }
   ```

5. **Vérification OCSP (Certificat Valide)**
   ```
   GET /check/123456789  # OCSP Service
   Réponse: { "status": "good" }
   ```

6. **Révocation du Certificat**
   ```
   POST /revoke  # CRL Service
   Body: { serial_number: "123456789", reason: "key_compromise" }
   ```

7. **Vérification Post-Révocation**
   ```
   GET /check/123456789  # OCSP Service
   Réponse: { "status": "revoked", "revocation_reason": "key_compromise" }
   ```

8. **Télécharger la CRL Mise à Jour**
   ```
   GET /crl?format=pem  # CRL Service
   ```

---

## 🛠️ Résolution de Problèmes

### Erreur CORS (Load Failed)
**Cause :** Accès direct au fichier HTML (`file://`)  
**Solution :** Utiliser `make api-docs` qui démarre un serveur HTTP

### 401 Unauthorized (HSM)
**Cause :** Header `X-API-Key` manquant ou incorrect  
**Solution :** Ajouter `X-API-Key: SECRET_HSM_KEY_POUR_CA`

### 503 Service Unavailable
**Cause :** Un service dépendant n'est pas démarré  
**Solution :** `make health` pour vérifier l'état de tous les services

### Connection Refused
**Cause :** Services Docker arrêtés  
**Solution :** `make up` pour démarrer tous les conteneurs

---

## 📊 Validation des Tests

### Checklist de Validation

- [ ] HSM : Génération de clés ✅
- [ ] HSM : Signature de données ✅
- [ ] Root CA : Certificat auto-signé généré ✅
- [ ] Root CA : Signature d'un intermédiaire ✅
- [ ] Intermediate CA : Émission d'un certificat utilisateur ✅
- [ ] CRL : Révocation d'un certificat ✅
- [ ] CRL : Téléchargement de la liste ✅
- [ ] OCSP : Vérification d'un certificat valide ✅
- [ ] OCSP : Vérification d'un certificat révoqué ✅
- [ ] Tous les services : `/health` retourne 200 ✅

---

## 🎓 Références

- **RFC 5280 :** X.509 Public Key Infrastructure Certificate and CRL Profile
- **RFC 6960 :** Online Certificate Status Protocol (OCSP)
- **RFC 3647 :** Certificate Policy and Certification Practices Framework
- **OpenAPI 3.0.3 :** [https://spec.openapis.org/oas/v3.0.3](https://spec.openapis.org/oas/v3.0.3)
- **Swagger UI :** [https://swagger.io/tools/swagger-ui/](https://swagger.io/tools/swagger-ui/)

---

**Auteur :** Projet PKI SOA  
**Date :** Décembre 2025  
**Version :** 1.0.0
