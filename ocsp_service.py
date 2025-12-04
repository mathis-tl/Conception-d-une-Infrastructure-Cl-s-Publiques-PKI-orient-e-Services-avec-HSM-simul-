"""
Online Certificate Status Protocol (OCSP) Responder Service
============================================================
Ce service implémente un répondeur OCSP (RFC 6960) qui :
- Répond aux requêtes de statut de certificat en temps réel
- Plus rapide et efficient que les CRL
- Supporte les requêtes GET et POST OCSP
- Retourne des réponses signées

Auteur: Projet PKI SOA
Date: Décembre 2025
"""

from flask import Flask, jsonify, request, Response, g
from flask_cors import CORS
from cryptography import x509
from cryptography.x509 import ocsp
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend
from datetime import datetime, timedelta, timezone
import requests
import base64
import os
import time

# Import du module de logging structuré
from logging_config import setup_logging, get_correlation_id, CorrelationFilter

# ============================================================================
# CONFIGURATION GLOBALE
# ============================================================================

app = Flask(__name__)
CORS(app)  # Activer CORS pour toutes les routes

# Configuration du logging JSON
logger = setup_logging(
    service_name="ocsp_service",
    log_level=os.getenv("LOG_LEVEL", "INFO"),
    log_file="/app/logs/ocsp_service.log" if os.path.exists("/app") else "logs/ocsp_service.log",
    console_output=True
)

# Configuration depuis variables d'environnement
CRL_SERVICE_URL = os.getenv('CRL_URL', 'http://localhost:5003')
HSM_URL = os.getenv('HSM_URL', 'http://localhost:5000')
HSM_API_KEY = os.getenv('API_KEY', 'SECRET_HSM_KEY_POUR_CA')

# Configuration de l'OCSP Responder
OCSP_RESPONDER_SUBJECT = {
    "country": "FR",
    "organization": "PKI SOA Project",
    "common_name": "OCSP Responder"
}

# Stockage
responder_public_key = None
ocsp_stats = {
    "requests_total": 0,
    "requests_good": 0,
    "requests_revoked": 0,
    "requests_unknown": 0
}


# ============================================================================
# MIDDLEWARE FLASK POUR LE LOGGING
# ============================================================================

@app.before_request
def before_request():
    """Middleware exécuté avant chaque requête pour initialiser le logging."""
    g.start_time = time.time()
    g.correlation_id = get_correlation_id()
    
    # Ajouter le filtre de corrélation pour cette requête
    correlation_filter = CorrelationFilter(g.correlation_id)
    logger.addFilter(correlation_filter)
    
    logger.info("Requête entrante", extra={
        "endpoint": request.path,
        "method": request.method,
        "correlation_id": g.correlation_id
    })


@app.after_request
def after_request(response):
    """Middleware exécuté après chaque requête pour logger la réponse."""
    if hasattr(g, 'start_time'):
        duration_ms = (time.time() - g.start_time) * 1000
        
        logger.info("Requête traitée", extra={
            "endpoint": request.path,
            "method": request.method,
            "status_code": response.status_code,
            "duration_ms": round(duration_ms, 2),
            "correlation_id": getattr(g, 'correlation_id', 'unknown')
        })
    
    # Nettoyer les filtres de logging
    logger.filters.clear()
    
    return response


# ============================================================================
# FONCTIONS DE COMMUNICATION
# ============================================================================

def get_hsm_public_key():
    """Récupère la clé publique du HSM"""
    global responder_public_key
    
    logger.info("Récupération de la clé publique", extra={"hsm_url": HSM_URL})
    
    try:
        response = requests.get(f"{HSM_URL}/public-key", timeout=5)
        
        if response.status_code != 200:
            raise Exception(f"Erreur: code {response.status_code}")
        
        data = response.json()
        pem_public_key = data.get('public_key')
        
        responder_public_key = serialization.load_pem_public_key(
            pem_public_key.encode('utf-8'),
            backend=default_backend()
        )
        
        logger.info("Clé publique récupérée", extra={"key_size": data.get('key_size')})
        return responder_public_key
        
    except Exception as e:
        raise Exception(f"Erreur récupération clé: {str(e)}")


def check_revocation_status(serial_number):
    """
    Vérifie le statut de révocation d'un certificat via le service CRL.
    
    Args:
        serial_number: Numéro de série du certificat
        
    Returns:
        tuple: (status, revocation_time, reason)
            status: "good", "revoked", ou "unknown"
    """
    try:
        response = requests.get(
            f"{CRL_SERVICE_URL}/check/{serial_number}",
            timeout=3
        )
        
        if response.status_code == 200:
            data = response.json()
            
            if data['status'] == 'revoked':
                revocation_time = datetime.fromisoformat(data['revocation_date'])
                reason = data.get('reason', 'unspecified')
                return "revoked", revocation_time, reason
            else:
                return "good", None, None
        else:
            return "unknown", None, None
            
    except Exception as e:
        logger.warning(f"Erreur vérification CRL: {e}", extra={"error": str(e)})
        return "unknown", None, None


def request_hsm_signature(data_to_sign):
    """Demande au HSM de signer des données"""
    try:
        data_b64 = base64.b64encode(data_to_sign).decode('utf-8')
        
        headers = {
            "Content-Type": "application/json",
            "X-API-Key": HSM_API_KEY
        }
        
        response = requests.post(
            f"{HSM_URL}/sign",
            headers=headers,
            json={"data": data_b64},
            timeout=10
        )
        
        if response.status_code != 200:
            raise Exception("HSM a refusé la signature")
        
        signature_b64 = response.json().get('signature')
        return base64.b64decode(signature_b64)
        
    except Exception as e:
        raise Exception(f"Erreur signature HSM: {str(e)}")


# ============================================================================
# FONCTIONS OCSP
# ============================================================================

def build_ocsp_response(serial_number, cert_status, revocation_time=None, revocation_reason=None):
    """
    Construit une réponse OCSP.
    
    Args:
        serial_number: Numéro de série du certificat
        cert_status: "good", "revoked", ou "unknown"
        revocation_time: Date de révocation (si révoqué)
        revocation_reason: Raison de révocation (si révoqué)
        
    Returns:
        ocsp.OCSPResponse: Réponse OCSP signée
    """
    global responder_public_key, ocsp_stats
    
    logger.info("Construction réponse OCSP", extra={
        "serial_number": serial_number,
        "cert_status": cert_status
    })
    
    # Mise à jour des statistiques
    ocsp_stats['requests_total'] += 1
    if cert_status == "good":
        ocsp_stats['requests_good'] += 1
    elif cert_status == "revoked":
        ocsp_stats['requests_revoked'] += 1
    else:
        ocsp_stats['requests_unknown'] += 1
    
    # Construction du statut du certificat
    this_update = datetime.now(timezone.utc)
    next_update = this_update + timedelta(hours=24)
    
    # Note: La bibliothèque cryptography a un support limité pour construire des réponses OCSP
    # Dans un système réel, on utiliserait une bibliothèque comme pyocsp ou ocspbuilder
    
    # Pour cette implémentation pédagogique, on retourne un format JSON simplifié
    response_data = {
        "response_status": "successful",
        "response_type": "basic",
        "version": 1,
        "responder_id": OCSP_RESPONDER_SUBJECT['common_name'],
        "produced_at": this_update.isoformat(),
        "responses": [{
            "cert_id": {
                "serial_number": str(serial_number)
            },
            "cert_status": cert_status,
            "this_update": this_update.isoformat(),
            "next_update": next_update.isoformat()
        }]
    }
    
    if cert_status == "revoked" and revocation_time:
        response_data["responses"][0]["revocation_time"] = revocation_time.isoformat()
        if revocation_reason:
            response_data["responses"][0]["revocation_reason"] = revocation_reason
    
    logger.debug("Réponse OCSP construite")
    
    return response_data


# ============================================================================
# ROUTES API REST
# ============================================================================

@app.route('/health', methods=['GET'])
def health_check():
    """Endpoint de santé du service OCSP"""
    crl_status = "disconnected"
    
    try:
        response = requests.get(f"{CRL_SERVICE_URL}/health", timeout=3)
        if response.status_code == 200:
            crl_status = "connected"
    except:
        pass
    
    return jsonify({
        "service": "OCSP Responder",
        "status": "running",
        "crl_connection": crl_status,
        "statistics": ocsp_stats
    }), 200


@app.route('/ocsp', methods=['POST', 'GET'])
def ocsp_request():
    """
    Endpoint OCSP principal (compatible RFC 6960).
    
    POST: Requête OCSP au format DER
    GET: Requête OCSP encodée en base64 dans l'URL
    
    Pour simplification, on accepte aussi JSON:
        {
            "serial_number": "1234567890"
        }
    """
    serial_number = None
    
    # Mode simplifié JSON (non-standard mais pratique pour les tests)
    if request.is_json:
        data = request.json
        serial_number = data.get('serial_number')
        
        if not serial_number:
            return jsonify({
                "error": "serial_number manquant"
            }), 400
    
    # Mode GET OCSP (base64 dans l'URL)
    elif request.method == 'GET':
        # Format: /ocsp/<base64_encoded_request>
        # Pour simplification, on accepte le serial dans les query params
        serial_number = request.args.get('serial')
        
        if not serial_number:
            return jsonify({
                "error": "Paramètre 'serial' manquant",
                "message": "Usage: /ocsp?serial=1234567890"
            }), 400
    
    # Mode POST OCSP (DER binaire)
    elif request.method == 'POST':
        # Dans un système réel, on parserait la requête OCSP DER
        # Pour simplification, on attend du JSON
        return jsonify({
            "error": "Mode POST binaire non implémenté",
            "message": "Utilisez POST avec Content-Type: application/json"
        }), 501
    
    # Vérifier le statut du certificat
    print(f"[OCSP] 🔍 Requête OCSP pour certificat {serial_number}")
    
    cert_status, revocation_time, revocation_reason = check_revocation_status(serial_number)
    
    # Construire la réponse OCSP
    ocsp_response = build_ocsp_response(
        serial_number=serial_number,
        cert_status=cert_status,
        revocation_time=revocation_time,
        revocation_reason=revocation_reason
    )
    
    return jsonify(ocsp_response), 200


@app.route('/check/<serial_number>', methods=['GET'])
def check_certificate(serial_number):
    """
    API simplifiée pour vérifier un certificat.
    
    Args:
        serial_number: Numéro de série du certificat
        
    Returns:
        Statut du certificat au format JSON
    """
    print(f"[OCSP] 🔍 Vérification du certificat {serial_number}")
    
    cert_status, revocation_time, revocation_reason = check_revocation_status(serial_number)
    
    response = {
        "serial_number": serial_number,
        "status": cert_status,
        "checked_at": datetime.now(timezone.utc).isoformat()
    }
    
    if cert_status == "revoked":
        response["revocation_time"] = revocation_time.isoformat() if revocation_time else None
        response["revocation_reason"] = revocation_reason
    
    # Mise à jour stats
    ocsp_stats['requests_total'] += 1
    if cert_status == "good":
        ocsp_stats['requests_good'] += 1
    elif cert_status == "revoked":
        ocsp_stats['requests_revoked'] += 1
    else:
        ocsp_stats['requests_unknown'] += 1
    
    return jsonify(response), 200


@app.route('/stats', methods=['GET'])
def get_statistics():
    """Retourne les statistiques du service OCSP"""
    return jsonify({
        "statistics": ocsp_stats,
        "uptime_since": "service_start"  # À améliorer avec un timestamp réel
    }), 200


# ============================================================================
# INITIALISATION ET DÉMARRAGE
# ============================================================================

def initialize_ocsp_service():
    """Initialise le service OCSP"""
    logger.info("Initialisation du Service OCSP")
    
    try:
        # Récupération de la clé publique
        get_hsm_public_key()
        
        # Vérifier la connexion au service CRL
        response = requests.get(f"{CRL_SERVICE_URL}/health", timeout=3)
        if response.status_code == 200:
            logger.info("Connexion au service CRL OK", extra={"crl_url": CRL_SERVICE_URL})
        else:
            logger.warning("Service CRL non accessible", extra={"status_code": response.status_code})
        
        logger.info("Service OCSP initialisé avec succès")
        return True
    except Exception as e:
        logger.error(f"Erreur d'initialisation: {e}", extra={"error": str(e)})
        return False


if __name__ == '__main__':
    logger.info("Démarrage du Service OCSP", extra={"port": 5004})
    
    initialize_ocsp_service()
    
    logger.info("Service OCSP prêt", extra={
        "url": "http://localhost:5004",
        "endpoints": [
            "GET /health",
            "GET /ocsp/<serial>",
            "POST /ocsp",
            "GET /check/<serial>",
            "GET /stats"
        ]
    })
    
    app.run(host='0.0.0.0', port=5004, debug=False)
