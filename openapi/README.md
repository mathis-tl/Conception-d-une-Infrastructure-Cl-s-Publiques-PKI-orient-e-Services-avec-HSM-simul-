# 📖 Documentation API - PKI SOA

Ce dossier contient les spécifications OpenAPI 3.0 pour tous les services de l'infrastructure PKI.

## 📁 Fichiers

### Spécifications OpenAPI (YAML)

| Fichier | Service | Port | Description |
|---------|---------|------|-------------|
| `hsm_api.yaml` | HSM Simulé | 5000 | Génération de clés et signatures cryptographiques |
| `rootca_api.yaml` | Root CA | 5002 | Certificats racine et signature de CA intermédiaires |
| `intermediateca_api.yaml` | Intermediate CA | 5001 | Émission de certificats utilisateurs |
| `crl_api.yaml` | CRL Service | 5003 | Liste de révocation de certificats (CRL) |
| `ocsp_api.yaml` | OCSP Responder | 5004 | Vérification en temps réel (OCSP) |

### Interface Web

| Fichier | Description |
|---------|-------------|
| `index.html` | Interface Swagger UI interactive pour tester les API |

---

## 🚀 Utilisation

### Option 1 : Interface Web (Recommandé)

**Ouvrir dans un navigateur :**

```bash
# Depuis ce dossier
open index.html
```

L'interface permet de :
- ✅ Visualiser toutes les API dans une interface interactive
- ✅ Tester les endpoints directement depuis le navigateur
- ✅ Voir les schémas de données et exemples
- ✅ Basculer entre les 5 services facilement

### Option 2 : Swagger Editor en ligne

1. Aller sur [editor.swagger.io](https://editor.swagger.io/)
2. `File` → `Import URL` ou copier-coller le contenu YAML
3. L'éditeur affiche la documentation interactive

### Option 3 : VS Code avec extension

**Extensions recommandées :**
- **Swagger Viewer** (Arjun G)
- **OpenAPI (Swagger) Editor** (42Crunch)

```bash
# Installer depuis VS Code
code --install-extension Arjun.swagger-viewer
```

**Utilisation :**
1. Ouvrir un fichier `.yaml`
2. `Cmd+Shift+P` → "Preview Swagger"

### Option 4 : CLI avec Swagger UI

```bash
# Installer swagger-ui-watcher
npm install -g swagger-ui-watcher

# Lancer le serveur
cd openapi/
swagger-ui-watcher hsm_api.yaml
```

---

## 📝 Structure des Spécifications

Chaque fichier OpenAPI contient :

### 1. **Informations générales**
- Titre et description du service
- Version de l'API
- Contact et licence

### 2. **Serveurs**
- URL locale (`http://localhost:PORT`)
- URL Docker (`http://SERVICE:PORT`)

### 3. **Tags**
- Organisation logique des endpoints
- Groupement par fonctionnalité

### 4. **Paths (Endpoints)**
Pour chaque endpoint :
- Méthode HTTP (GET, POST, etc.)
- Paramètres (path, query, header)
- Corps de requête (schemas)
- Réponses possibles (200, 400, 500...)
- Exemples concrets

### 5. **Components**
- **Schemas** : Structures de données
- **Security Schemes** : Authentification (API Key, etc.)
- **Examples** : Données d'exemple

---

## 🔍 Exemples d'utilisation

### Tester l'endpoint HSM /sign

```bash
curl -X POST http://localhost:5000/sign \
  -H "Content-Type: application/json" \
  -H "X-API-Key: SECRET_HSM_KEY_POUR_CA" \
  -d '{
    "data": "SGVsbG8gV29ybGQh"
  }'
```

**Réponse attendue :**
```json
{
  "signature": "kF7vK9XmP2...",
  "algorithm": "RSA-PSS",
  "hash_algorithm": "SHA-256"
}
```

### Émettre un certificat via Intermediate CA

```bash
curl -X POST http://localhost:5001/issue-cert \
  -H "Content-Type: application/json" \
  -d '{
    "subject": {
      "country": "FR",
      "common_name": "alice@example.com"
    },
    "public_key_pem": "-----BEGIN PUBLIC KEY-----\n...\n-----END PUBLIC KEY-----\n"
  }'
```

### Vérifier un certificat via OCSP

```bash
curl -X POST http://localhost:5004/ocsp \
  -H "Content-Type: application/json" \
  -d '{
    "serial_number": "123456789"
  }'
```

---

## 🎨 Personnalisation

### Modifier les URLs de serveur

Dans chaque fichier YAML, section `servers` :

```yaml
servers:
  - url: https://pki.example.com/hsm
    description: Serveur de production
  - url: http://localhost:5000
    description: Serveur de développement
```

### Ajouter de nouveaux endpoints

1. Ajouter le path sous `paths:`
2. Définir les schémas dans `components/schemas`
3. Ajouter des exemples dans `examples`
4. Tester avec Swagger UI

---

## ✅ Validation

### Valider les fichiers OpenAPI

```bash
# Installer swagger-cli
npm install -g @apidevtools/swagger-cli

# Valider un fichier
swagger-cli validate hsm_api.yaml
swagger-cli validate rootca_api.yaml
# etc.
```

### Linter avec Spectral

```bash
# Installer Spectral
npm install -g @stoplight/spectral-cli

# Analyser un fichier
spectral lint hsm_api.yaml
```

---

## 📚 Ressources

### OpenAPI 3.0
- [Spécification officielle](https://swagger.io/specification/)
- [Guide OpenAPI](https://oai.github.io/Documentation/)
- [Éditeur Swagger](https://editor.swagger.io/)

### Outils
- [Swagger UI](https://swagger.io/tools/swagger-ui/)
- [Postman](https://www.postman.com/) - Import OpenAPI
- [Insomnia](https://insomnia.rest/) - Client API avec support OpenAPI

### Standards PKI
- [RFC 5280](https://www.rfc-editor.org/rfc/rfc5280) - X.509 Certificates
- [RFC 6960](https://www.rfc-editor.org/rfc/rfc6960) - OCSP Protocol

---

## 🔄 Génération de code

### Générer un client Python

```bash
npm install -g @openapitools/openapi-generator-cli

openapi-generator-cli generate \
  -i hsm_api.yaml \
  -g python \
  -o ./clients/python-hsm
```

### Générer un client JavaScript

```bash
openapi-generator-cli generate \
  -i intermediateca_api.yaml \
  -g javascript \
  -o ./clients/js-ca
```

---

**Dernière mise à jour :** 3 décembre 2025  
**Version :** 1.0.0  
**Conformité :** OpenAPI 3.0.3
