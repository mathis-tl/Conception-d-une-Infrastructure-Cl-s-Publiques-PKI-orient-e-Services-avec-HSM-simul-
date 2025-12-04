# 📊 Logging Structuré JSON - Guide d'Implémentation

## ✅ Phase 5.1 - Logging Structuré (COMPLÉTÉ)

**Date de complétion :** 3 décembre 2025  
**Status :** ✅ Implémenté et testé avec succès

---

## 🎯 Objectifs Atteints

### 1. Format JSON Structuré ✅
- **Avant :** Logs textuels avec `print()`
- **Après :** Logs JSON parsables et agrégables

**Exemple de log :**
```json
{
  "timestamp": "2025-12-03T17:57:51.422277+00:00",
  "level": "INFO",
  "logger": "hsm_service",
  "service": "hsm_service",
  "message": "Clé publique fournie",
  "correlation_id": "30f86b39",
  "endpoint": "/public-key",
  "method": "GET",
  "status_code": 200,
  "duration_ms": 2.54,
  "extra": {
    "format": "PEM",
    "key_size": 2048
  }
}
```

### 2. Niveaux de Log Hiérarchisés ✅
- **DEBUG :** Détails techniques pour le débogage
- **INFO :** Événements normaux (requêtes, opérations)
- **WARNING :** Situations anormales mais gérables
- **ERROR :** Erreurs nécessitant attention
- **CRITICAL :** Pannes système

### 3. Correlation IDs ✅
- ID unique par requête (ex: `30f86b39`)
- Permet de tracer toutes les opérations d'une requête
- Facilite le debugging distribué

### 4. Métadonnées Contextuelles ✅
- **Timestamp ISO 8601 :** Format universel avec timezone
- **Service name :** Identifie la source du log
- **Endpoint & Method :** Contexte HTTP
- **Duration :** Performance tracking
- **Extra fields :** Données custom

### 5. Rotation des Logs ✅
- **Max size :** 10 MB par fichier
- **Backup count :** 5 fichiers conservés
- **Encodage :** UTF-8

---

## 📁 Fichiers Créés

### `/logging_config.py` (298 lignes)
Module centralisé de configuration du logging.

**Classes principales :**
- `JSONFormatter` : Formateur personnalisé pour logs JSON
- `CorrelationFilter` : Filtre pour ajouter correlation_id
- `setup_logging()` : Fonction de configuration

**Features :**
- Formatage JSON automatique
- Gestion des exceptions avec traceback
- Support console + fichier
- Rotation automatique

### `/Dockerfile.hsm` (modifié)
Ajout de :
```dockerfile
COPY logging_config.py .
RUN mkdir -p /app/logs
ENV LOG_LEVEL=${LOG_LEVEL:-INFO}
```

### `/docker-compose.yml` (modifié)
Ajout de :
- Volume `pki_logs` pour persistance
- Variable `LOG_LEVEL` configurable
- Mount du volume dans chaque service

---

## 🔧 Implémentation

### Étapes d'Intégration dans un Service

#### 1. Import du Module
```python
from logging_config import setup_logging, get_correlation_id, CorrelationFilter
```

#### 2. Configuration du Logger
```python
logger = setup_logging(
    service_name="hsm_service",
    log_level=os.getenv("LOG_LEVEL", "INFO"),
    log_file="/app/logs/hsm_service.log",
    console_output=True
)
```

#### 3. Middleware Flask

**Before Request :**
```python
@app.before_request
def before_request():
    g.start_time = time.time()
    g.correlation_id = get_correlation_id()
    
    correlation_filter = CorrelationFilter(g.correlation_id)
    logger.addFilter(correlation_filter)
    
    logger.info(
        "Requête entrante",
        extra={
            "method": request.method,
            "endpoint": request.path,
            "remote_addr": request.remote_addr
        }
    )
```

**After Request :**
```python
@app.after_request
def after_request(response):
    duration_ms = (time.time() - g.start_time) * 1000
    
    logger.info(
        "Requête traitée",
        extra={
            "method": request.method,
            "endpoint": request.path,
            "status_code": response.status_code,
            "duration_ms": round(duration_ms, 2)
        }
    )
    
    logger.filters.clear()
    return response
```

#### 4. Logs dans le Code Métier

**Remplacer :**
```python
print("[HSM] 🔐 Génération de clés...")
```

**Par :**
```python
logger.info("Génération de clés", extra={"key_size": 2048, "algorithm": "RSA"})
```

---

## 📊 Exemples de Logs Générés

### Healthcheck
```json
{
  "timestamp": "2025-12-03T17:57:37.497191+00:00",
  "level": "INFO",
  "logger": "hsm_service",
  "service": "hsm_service",
  "message": "Requête traitée",
  "correlation_id": "1a73683a",
  "endpoint": "/health",
  "method": "GET",
  "status_code": 200,
  "duration_ms": 1.18
}
```

### Récupération Clé Publique
```json
{
  "timestamp": "2025-12-03T17:57:51.422277+00:00",
  "level": "INFO",
  "logger": "hsm_service",
  "service": "hsm_service",
  "message": "Clé publique fournie",
  "correlation_id": "30f86b39",
  "extra": {
    "format": "PEM",
    "key_size": 2048
  }
}
```

### Exception (Exemple)
```json
{
  "timestamp": "2025-12-03T17:47:44.963146+00:00",
  "level": "ERROR",
  "logger": "hsm_service",
  "service": "hsm_service",
  "message": "Erreur critique",
  "correlation_id": "req-abc-123",
  "exception": {
    "type": "ZeroDivisionError",
    "message": "division by zero",
    "traceback": "Traceback (most recent call last):\n  File \"...\", line 223\n    1 / 0\nZeroDivisionError: division by zero"
  }
}
```

---

## 🧪 Tests et Validation

### Commandes de Test

#### 1. Tester le Module Standalone
```bash
python3 logging_config.py
```

#### 2. Voir les Logs du Service HSM
```bash
docker logs pki_hsm --tail 50
```

#### 3. Filtrer par Niveau
```bash
docker logs pki_hsm 2>&1 | grep '"level": "ERROR"'
```

#### 4. Suivre les Logs en Temps Réel
```bash
docker logs pki_hsm -f
```

#### 5. Parser les Logs JSON
```bash
docker logs pki_hsm --tail 10 | jq '.'
```

### Validation des Critères

- [x] ✅ Format JSON valide (parsable avec `jq`)
- [x] ✅ Timestamps ISO 8601 avec timezone UTC
- [x] ✅ Correlation IDs uniques par requête
- [x] ✅ Niveaux de log appropriés (INFO, ERROR, etc.)
- [x] ✅ Contexte HTTP complet (method, endpoint, status_code)
- [x] ✅ Durée de traitement en millisecondes
- [x] ✅ Gestion des exceptions avec traceback
- [x] ✅ Rotation des logs (10 MB max, 5 fichiers)
- [x] ✅ Volume Docker pour persistance

---

## 📈 Bénéfices

### 1. Observabilité Améliorée
- Logs structurés faciles à parser
- Agrégation et analyse automatisée
- Traçabilité end-to-end avec correlation IDs

### 2. Debugging Facilité
- Filtrage précis par niveau, service, endpoint
- Contexte complet de chaque requête
- Stack traces formatées

### 3. Monitoring Production
- Intégration facile avec ELK Stack, Splunk, Datadog
- Métriques extraites automatiquement (durées, status codes)
- Alerting basé sur patterns JSON

### 4. Conformité
- Logs auditables avec timestamps précis
- Traçabilité des opérations sensibles (signatures, révocations)
- Rotation et rétention automatique

---

## 🚀 Prochaines Étapes

### Services Restants à Migrer (15-20h total)

#### 1. Root CA Service (2-3h)
- [ ] Intégrer `logging_config.py`
- [ ] Middleware Flask
- [ ] Remplacer tous les `print()`
- [ ] Tester et valider

#### 2. Intermediate CA Service (2-3h)
- [ ] Même processus que Root CA
- [ ] Logs spécifiques pour émission de certificats

#### 3. CRL Service (2-3h)
- [ ] Logs pour révocations
- [ ] Statistiques de génération CRL

#### 4. OCSP Service (2-3h)
- [ ] Logs pour vérifications OCSP
- [ ] Temps de réponse

#### 5. Métriques Prometheus (4-5h)
- [ ] Endpoint `/metrics` sur chaque service
- [ ] Compteurs, gauges, histogrammes
- [ ] Dashboard Grafana

#### 6. Tests d'Intégration (5-6h)
- [ ] Tests end-to-end avec validation des logs
- [ ] CI/CD avec GitHub Actions

---

## 🎓 Références

- **Python Logging :** https://docs.python.org/3/library/logging.html
- **Structured Logging Best Practices :** https://www.loggly.com/ultimate-guide/python-logging-basics/
- **ELK Stack :** https://www.elastic.co/what-is/elk-stack
- **OpenTelemetry :** https://opentelemetry.io/

---

**Auteur :** Projet PKI SOA  
**Date :** Décembre 2025  
**Version :** 1.0.0  
**Status :** Phase 5.1 Complétée ✅
