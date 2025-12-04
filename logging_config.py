"""
Configuration centralisée du logging structuré (JSON)
======================================================
Ce module configure le logging pour tous les services PKI.
Format JSON pour faciliter l'analyse et l'agrégation des logs.

Auteur: Projet PKI SOA
Date: Décembre 2025
"""

import logging
import json
import sys
from datetime import datetime, timezone
from typing import Any, Dict
import uuid


class JSONFormatter(logging.Formatter):
    """
    Formateur de logs au format JSON structuré.
    
    Format de sortie:
    {
        "timestamp": "2025-12-03T17:50:00.123456Z",
        "level": "INFO",
        "logger": "hsm_service",
        "message": "Clés HSM initialisées",
        "correlation_id": "abc-123-def",
        "extra": {...}
    }
    """
    
    def __init__(self, service_name: str = "pki_service"):
        super().__init__()
        self.service_name = service_name
    
    def format(self, record: logging.LogRecord) -> str:
        """Formatte un enregistrement de log en JSON"""
        
        # Données de base
        log_data: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "service": self.service_name,
            "message": record.getMessage(),
        }
        
        # Ajout du correlation_id si présent
        if hasattr(record, 'correlation_id'):
            log_data["correlation_id"] = record.correlation_id
        
        # Ajout de l'endpoint HTTP si présent
        if hasattr(record, 'endpoint'):
            log_data["endpoint"] = record.endpoint
        
        # Ajout de la méthode HTTP si présente
        if hasattr(record, 'method'):
            log_data["method"] = record.method
        
        # Ajout du status code si présent
        if hasattr(record, 'status_code'):
            log_data["status_code"] = record.status_code
        
        # Ajout de la durée si présente
        if hasattr(record, 'duration_ms'):
            log_data["duration_ms"] = record.duration_ms
        
        # Informations sur l'exception si présente
        if record.exc_info:
            log_data["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": self.formatException(record.exc_info)
            }
        
        # Ajout des champs personnalisés (extra)
        extra_fields = {}
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'created', 'filename', 'funcName',
                          'levelname', 'levelno', 'lineno', 'module', 'msecs',
                          'message', 'pathname', 'process', 'processName',
                          'relativeCreated', 'thread', 'threadName', 'exc_info',
                          'exc_text', 'stack_info', 'correlation_id', 'endpoint',
                          'method', 'status_code', 'duration_ms']:
                extra_fields[key] = value
        
        if extra_fields:
            log_data["extra"] = extra_fields
        
        return json.dumps(log_data, ensure_ascii=False)


def setup_logging(
    service_name: str,
    log_level: str = "INFO",
    log_file: str = None,
    console_output: bool = True
) -> logging.Logger:
    """
    Configure le logging pour un service PKI.
    
    Args:
        service_name: Nom du service (ex: "hsm_service")
        log_level: Niveau de log (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Chemin du fichier de log (optionnel)
        console_output: Afficher les logs sur la console
    
    Returns:
        Logger configuré
    
    Exemple:
        logger = setup_logging("hsm_service", "INFO", "/var/log/hsm.log")
        logger.info("Service démarré", extra={"port": 5000})
    """
    
    # Création du logger
    logger = logging.getLogger(service_name)
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Suppression des handlers existants pour éviter les doublons
    logger.handlers.clear()
    
    # Formateur JSON
    json_formatter = JSONFormatter(service_name)
    
    # Handler pour la console
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, log_level.upper()))
        console_handler.setFormatter(json_formatter)
        logger.addHandler(console_handler)
    
    # Handler pour le fichier avec rotation
    if log_file:
        from logging.handlers import RotatingFileHandler
        
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,  # Garder 5 fichiers de backup
            encoding='utf-8'
        )
        file_handler.setLevel(getattr(logging, log_level.upper()))
        file_handler.setFormatter(json_formatter)
        logger.addHandler(file_handler)
    
    # Désactiver la propagation pour éviter les doublons
    logger.propagate = False
    
    return logger


def get_correlation_id() -> str:
    """
    Génère un ID de corrélation unique pour tracer une requête.
    
    Returns:
        UUID au format court (8 caractères)
    
    Exemple:
        correlation_id = get_correlation_id()  # "a3b4c5d6"
    """
    return str(uuid.uuid4())[:8]


class CorrelationFilter(logging.Filter):
    """
    Filtre pour ajouter un correlation_id à tous les logs d'une requête.
    
    Usage:
        filter = CorrelationFilter(correlation_id="abc123")
        logger.addFilter(filter)
    """
    
    def __init__(self, correlation_id: str = None):
        super().__init__()
        self.correlation_id = correlation_id or get_correlation_id()
    
    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = self.correlation_id
        return True


# ============================================================================
# EXEMPLE D'UTILISATION
# ============================================================================

if __name__ == "__main__":
    # Configuration du logging pour un service
    logger = setup_logging(
        service_name="test_service",
        log_level="DEBUG",
        log_file="logs/test.log",
        console_output=True
    )
    
    # Logs simples
    logger.debug("Ceci est un message de debug")
    logger.info("Service démarré avec succès")
    logger.warning("Attention: limite de ressources atteinte")
    logger.error("Erreur lors de la connexion à la base de données")
    
    # Logs avec contexte
    logger.info("Requête HTTP reçue", extra={
        "endpoint": "/api/certificate",
        "method": "POST",
        "status_code": 200,
        "duration_ms": 45.2
    })
    
    # Logs avec correlation ID
    correlation_filter = CorrelationFilter("req-abc-123")
    logger.addFilter(correlation_filter)
    
    logger.info("Traitement de la requête démarré")
    logger.info("Validation des données OK")
    logger.info("Certificat émis avec succès")
    
    # Logs d'exception
    try:
        1 / 0
    except Exception as e:
        logger.exception("Erreur critique détectée")
    
    print("\n✅ Tests de logging terminés. Vérifiez logs/test.log")
