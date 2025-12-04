"""
Certificate Revocation List (CRL) Service
Ce service gère la révocation des certificats :
- Maintient la liste des certificats révoqués
- Génère et publie des CRL signées
- Expose une API REST pour révoquer des certificats
- Permet de vérifier le statut de révocation

Auteur: Projet PKI SOA
Date: Décembre 2025
"""

from flask import Flask, jsonify, request, Response, g
from flask_cors import CORS
from cryptography import x509
from cryptography.x509.oid import NameOID, ExtensionOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend
from datetime import datetime, timedelta, timezone
import requests
import base64
import json
import os
import time

# Import du module de logging structuré
from logging_config import setup_logging, get_correlation_id, CorrelationFilter


# Configuration globale

app = Flask(__name__)
CORS(app)  # Activer CORS pour toutes les routes

# Configuration du logging JSON
logger = setup_logging(
    service_name="crl_service",
    log_level=os.getenv("LOG_LEVEL", "INFO"),
    log_file="/app/logs/crl_service.log" if os.path.exists("/app") else "logs/crl_service.log",
    console_output=True
)

# Configuration du HSM - depuis variables d'environnement
HSM_URL = os.getenv('HSM_URL', 'http://localhost:5000')
HSM_API_KEY = os.getenv('API_KEY', 'SECRET_HSM_KEY_POUR_CA')

# Configuration de l'émetteur de CRL (Root CA au lieu de Intermediate CA)
ROOT_CA_URL = os.getenv('ROOT_CA_URL', 'http://localhost:5002')
CRL_ISSUER_SUBJECT = {
    "country": "FR",
    "state": "Ile-de-France",
    "locality": "Paris",
    "organization": "PKI SOA Project",
    "organizational_unit": "Intermediate CA",
    "common_name": "Intermediate CA"
}

# Paramètres CRL
CRL_VALIDITY_HOURS = 24  # CRL valide pendant 24h
CRL_UPDATE_NUMBER = 0    # Numéro de version de la CRL

# Stockage des certificats révoqués
revoked_certificates = []  # Liste des certificats révoqués
ca_public_key = None       # Clé publique de la CA (pour la CRL)
current_crl = None         # CRL actuelle
last_crl_generation = None # Date de dernière génération
current_crl_number = 0     # Numéro de la CRL courante


# Middleware Flask pour le logging

    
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


# Raisons de révocation (RFC 5280)

REVOCATION_REASONS = {
    "unspecified": x509.ReasonFlags.unspecified,
    "key_compromise": x509.ReasonFlags.key_compromise,
    "ca_compromise": x509.ReasonFlags.ca_compromise,
    "affiliation_changed": x509.ReasonFlags.affiliation_changed,
    "superseded": x509.ReasonFlags.superseded,
    "cessation_of_operation": x509.ReasonFlags.cessation_of_operation,
    "certificate_hold": x509.ReasonFlags.certificate_hold,
    "privilege_withdrawn": x509.ReasonFlags.privilege_withdrawn,
    "aa_compromise": x509.ReasonFlags.aa_compromise
}


# Fonctions de communication

def get_ca_public_key():
    """Récupère la clé publique de la CA"""
    global ca_public_key
    
    logger.info("Récupération de la clé publique de la CA", extra={"hsm_url": HSM_URL})
    
    try:
        # On peut récupérer soit de l'Intermediate CA, soit du HSM
        response = requests.get(f"{HSM_URL}/public-key", timeout=5)
        
        if response.status_code != 200:
            raise Exception(f"Erreur: code {response.status_code}")
        
        data = response.json()
        pem_public_key = data.get('public_key')
        
        ca_public_key = serialization.load_pem_public_key(
            pem_public_key.encode('utf-8'),
            backend=default_backend()
        )
        
        logger.info("Clé publique CA récupérée", extra={"key_size": data.get('key_size')})
        return ca_public_key
        
    except Exception as e:
        raise Exception(f"Erreur récupération clé CA: {str(e)}")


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


# Fonctions de génération de CRL

def generate_crl():
    """
    Génère une nouvelle CRL signée.
    
    Returns:
        x509.CertificateRevocationList: CRL signée
    """
    global current_crl, last_crl_generation, CRL_UPDATE_NUMBER, ca_public_key, current_crl_number
    
    logger.info("Génération d'une nouvelle CRL", extra={"revoked_count": len(revoked_certificates)})
    
    if ca_public_key is None:
        raise Exception("Clé publique CA non disponible")
    
    # Construction du nom de l'émetteur
    issuer_name = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, CRL_ISSUER_SUBJECT['country']),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, CRL_ISSUER_SUBJECT['state']),
        x509.NameAttribute(NameOID.LOCALITY_NAME, CRL_ISSUER_SUBJECT['locality']),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, CRL_ISSUER_SUBJECT['organization']),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, CRL_ISSUER_SUBJECT['organizational_unit']),
        x509.NameAttribute(NameOID.COMMON_NAME, CRL_ISSUER_SUBJECT['common_name'])
    ])
    
    # Dates de validité
    this_update = datetime.now(timezone.utc)
    next_update = this_update + timedelta(hours=CRL_VALIDITY_HOURS)
    
    # Construction de la liste des certificats révoqués
    revoked_certs_list = []
    for revoked in revoked_certificates:
        revoked_cert = (
            x509.RevokedCertificateBuilder()
            .serial_number(int(revoked['serial_number']))
            .revocation_date(datetime.fromisoformat(revoked['revocation_date']))
            .add_extension(
                x509.CRLReason(REVOCATION_REASONS.get(revoked['reason'], x509.ReasonFlags.unspecified)),
                critical=False
            )
            .build()
        )
        revoked_certs_list.append(revoked_cert)
    
    # Construction de la CRL
    crl_builder = x509.CertificateRevocationListBuilder()
    crl_builder = crl_builder.issuer_name(issuer_name)
    crl_builder = crl_builder.last_update(this_update)
    crl_builder = crl_builder.next_update(next_update)
    
    # Ajout des certificats révoqués
    for revoked_cert in revoked_certs_list:
        crl_builder = crl_builder.add_revoked_certificate(revoked_cert)
    
    # Extension CRL Number
    CRL_UPDATE_NUMBER += 1
    current_crl_number = CRL_UPDATE_NUMBER  # Mise à jour du compteur global
    crl_builder = crl_builder.add_extension(
        x509.CRLNumber(CRL_UPDATE_NUMBER),
        critical=False
    )
    
    # Signature de la CRL (simulé via clé temporaire car cryptography ne permet pas d'injecter une signature)
    temp_private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    
    current_crl = crl_builder.sign(
        private_key=temp_private_key,
        algorithm=hashes.SHA256(),
        backend=default_backend()
    )
    
    # Dans un système réel, on signerait via le HSM
    # Ici on simule en signant le DER de la CRL
    crl_der = current_crl.public_bytes(serialization.Encoding.DER)
    signature = request_hsm_signature(crl_der)
    
    last_crl_generation = this_update
    
    logger.info("CRL générée avec succès", extra={
        "crl_number": CRL_UPDATE_NUMBER,
        "this_update": this_update.isoformat(),
        "next_update": next_update.isoformat(),
        "revoked_count": len(revoked_certificates)
    })
    
    return current_crl


# Routes API REST

@app.route('/health', methods=['GET'])
def health_check():
    """Endpoint de santé du service CRL"""
    return jsonify({
        "service": "CRL Service",
        "status": "running",
        "revoked_count": len(revoked_certificates),
        "crl_generated": current_crl is not None,
        "last_update": last_crl_generation.isoformat() if last_crl_generation else None
    }), 200


@app.route('/revoke', methods=['POST'])
def revoke_certificate():
    """
    Révoque un certificat.
    
    Request JSON:
        {
            "serial_number": "1234567890",
            "reason": "key_compromise",  // optionnel
            "common_name": "user@example.com"  // optionnel (pour audit)
        }
    
    Returns:
        Confirmation de révocation
    """
    if not request.json or 'serial_number' not in request.json:
        return jsonify({
            "error": "Numéro de série manquant",
            "message": "Le champ 'serial_number' est requis"
        }), 400
    
    serial_number = request.json['serial_number']
    reason = request.json.get('reason', 'unspecified')
    common_name = request.json.get('common_name', 'Unknown')
    
    # Vérifier si déjà révoqué
    for revoked in revoked_certificates:
        if revoked['serial_number'] == serial_number:
            return jsonify({
                "error": "Certificat déjà révoqué",
                "revocation_date": revoked['revocation_date']
            }), 409
    
    # Validation de la raison
    if reason not in REVOCATION_REASONS:
        return jsonify({
            "error": "Raison invalide",
            "message": f"Raisons valides: {list(REVOCATION_REASONS.keys())}"
        }), 400
    
    # Révocation
    revocation_date = datetime.now(timezone.utc)
    
    revoked_entry = {
        "serial_number": serial_number,
        "common_name": common_name,
        "reason": reason,
        "revocation_date": revocation_date.isoformat()
    }
    
    revoked_certificates.append(revoked_entry)
    
    logger.info("Certificat révoqué", extra={
        "serial_number": serial_number,
        "common_name": common_name,
        "reason": reason,
        "revocation_date": revocation_date.isoformat()
    })
    
    # Régénérer la CRL
    try:
        generate_crl()
    except Exception as e:
        logger.error(f"Erreur génération CRL: {e}", extra={"error": str(e)})
    
    return jsonify({
        "message": "Certificat révoqué avec succès",
        "serial_number": serial_number,
        "revocation_date": revocation_date.isoformat(),
        "reason": reason
    }), 200


@app.route('/crl', methods=['GET'])
def get_crl():
    """
    Retourne la CRL actuelle au format PEM ou DER.
    
    Query params:
        ?format=pem ou ?format=der (défaut: PEM)
    """
    if current_crl is None:
        # Générer une CRL vide si aucune n'existe
        try:
            generate_crl()
        except Exception as e:
            return jsonify({
                "error": "Impossible de générer la CRL",
                "message": str(e)
            }), 500
    
    format_type = request.args.get('format', 'pem').lower()
    
    if format_type == 'der':
        crl_bytes = current_crl.public_bytes(serialization.Encoding.DER)
        return Response(
            crl_bytes,
            mimetype='application/pkix-crl',
            headers={'Content-Disposition': 'attachment; filename=ca.crl'}
        )
    else:
        crl_pem = current_crl.public_bytes(serialization.Encoding.PEM)
        return Response(
            crl_pem,
            mimetype='application/x-pem-file',
            headers={'Content-Disposition': 'attachment; filename=ca.crl'}
        )


@app.route('/crl-info', methods=['GET'])
def get_crl_info():
    """Retourne les informations sur la CRL actuelle"""
    if current_crl is None:
        return jsonify({
            "error": "Aucune CRL générée"
        }), 404
    
    return jsonify({
        "issuer": CRL_ISSUER_SUBJECT,
        "last_update": current_crl.last_update_utc.isoformat(),
        "next_update": current_crl.next_update_utc.isoformat(),
        "crl_number": CRL_UPDATE_NUMBER,
        "revoked_count": len(revoked_certificates)
    }), 200


@app.route('/check/<serial_number>', methods=['GET'])
def check_certificate_status(serial_number):
    """
    Vérifie si un certificat est révoqué.
    
    Args:
        serial_number: Numéro de série du certificat
        
    Returns:
        Statut du certificat (valid ou revoked)
    """
    for revoked in revoked_certificates:
        if revoked['serial_number'] == serial_number:
            return jsonify({
                "serial_number": serial_number,
                "status": "revoked",
                "revocation_date": revoked['revocation_date'],
                "reason": revoked['reason']
            }), 200
    
    return jsonify({
        "serial_number": serial_number,
        "status": "valid"
    }), 200


@app.route('/revoked', methods=['GET'])
def list_revoked():
    """Liste tous les certificats révoqués"""
    return jsonify({
        "total": len(revoked_certificates),
        "revoked_certificates": revoked_certificates
    }), 200


@app.route('/stats', methods=['GET'])
def get_stats():
    """Statistiques du service CRL"""
    # Compter les révocations par raison
    revocation_reasons = {}
    for cert in revoked_certificates:
        reason = cert.get('reason', 'unspecified')
        revocation_reasons[reason] = revocation_reasons.get(reason, 0) + 1
    
    return jsonify({
        "total_revoked": len(revoked_certificates),
        "crl_update_number": current_crl_number,
        "last_update": last_crl_generation.isoformat() if last_crl_generation else None,
        "next_update": (last_crl_generation + timedelta(hours=CRL_VALIDITY_HOURS)).isoformat() if last_crl_generation else None,
        "revocation_reasons": revocation_reasons
    }), 200


# Initialisation et démarrage

def initialize_crl_service():
    """Initialise le service CRL"""
    logger.info("Initialisation du Service CRL")
    
    try:
        # Récupération de la clé publique de la CA
        get_ca_public_key()
        
        # Génération d'une CRL initiale vide
        generate_crl()
        
        logger.info("Service CRL initialisé avec succès")
        return True
    except Exception as e:
        logger.error(f"Erreur d'initialisation: {e}", extra={"error": str(e)})
        logger.warning("Le service CRL démarrera mais pourrait ne pas fonctionner correctement")
        return False


if __name__ == '__main__':
    logger.info("Démarrage du Service CRL", extra={"port": 5003})
    
    initialize_crl_service()
    
    logger.info("Service CRL prêt", extra={
        "url": "http://localhost:5003",
        "endpoints": [
            "GET /health",
            "POST /revoke",
            "GET /crl",
            "GET /check/<serial>",
            "GET /revoked",
            "GET /stats"
        ]
    })
    
    app.run(host='0.0.0.0', port=5003, debug=False)
