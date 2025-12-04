"""
HSM Simulé - Service de Gestion des Clés et Signatures

Ce service simule un Hardware Security Module (HSM) qui :
- Génère et stocke la clé privée CA en mémoire (isolation)
- Expose la clé publique via API REST
- Fournit un endpoint sécurisé pour la signature

Auteur: Projet PKI SOA
Date: Décembre 2025
"""

from flask import Flask, jsonify, request, g
from flask_cors import CORS
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.backends import default_backend
import os
import time
import base64

# Import du module de logging structuré
from logging_config import setup_logging, get_correlation_id, CorrelationFilter

# Configuration globale
app = Flask(__name__)
CORS(app)  # Activer CORS pour toutes les routes

# Configuration du logging JSON
logger = setup_logging(
    service_name="hsm_service",
    log_level=os.getenv("LOG_LEVEL", "INFO"),
    log_file="/app/logs/hsm_service.log" if os.path.exists("/app") else "logs/hsm_service.log",
    console_output=True
)

# Clé API pour sécuriser l'accès à l'endpoint de signature
API_KEY = os.getenv("API_KEY", "SECRET_HSM_KEY_POUR_CA")

# Variables globales pour stocker les clés en mémoire (isolation du HSM)
private_key = None
public_key = None


# Middleware pour le logging des requêtes HTTP
@app.before_request
def before_request():
    """Initialise le contexte de la requête avec correlation ID et timestamp"""
    g.start_time = time.time()
    g.correlation_id = get_correlation_id()
    
    # Ajouter le filtre de corrélation au logger
    correlation_filter = CorrelationFilter(g.correlation_id)
    logger.addFilter(correlation_filter)
    
    logger.info(
        f"Requête entrante",
        extra={
            "method": request.method,
            "endpoint": request.path,
            "remote_addr": request.remote_addr
        }
    )


@app.after_request
def after_request(response):
    """Log la réponse avec durée de traitement"""
    duration_ms = (time.time() - g.start_time) * 1000
    
    logger.info(
        f"Requête traitée",
        extra={
            "method": request.method,
            "endpoint": request.path,
            "status_code": response.status_code,
            "duration_ms": round(duration_ms, 2)
        }
    )
    
    # Nettoyer le filtre de corrélation
    logger.filters.clear()
    
    return response


# Fonctions cryptographiques

def generate_hsm_keys():
    """
    Génère une paire de clés RSA (2048 bits) pour le HSM.
    
    La clé privée est stockée en mémoire dans une variable globale
    pour simuler l'isolation d'un véritable HSM.
    
    Returns:
        tuple: (private_key, public_key) - Objets de clés cryptographiques
    """
    global private_key, public_key
    
    logger.info("Génération de la paire de clés RSA", extra={"key_size": 2048, "algorithm": "RSA"})
    
    # Génération de la clé privée RSA
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    
    # Extraction de la clé publique
    public_key = private_key.public_key()
    
    logger.info("Paire de clés générée avec succès", extra={"status": "keys_generated"})
    logger.debug("Clé privée stockée en mémoire (isolée)")
    
    return private_key, public_key


def sign_data(data_to_sign):
    """
    Signe des données avec la clé privée du HSM.
    
    Utilise RSA-PSS (Probabilistic Signature Scheme) avec SHA-256
    pour une sécurité cryptographique optimale.
    
    Args:
        data_to_sign (bytes): Données à signer
        
    Returns:
        bytes: Signature cryptographique
        
    Raises:
        ValueError: Si la clé privée n'est pas initialisée
    """
    global private_key
    
    if private_key is None:
        raise ValueError("HSM non initialisé - clé privée non disponible")
    
    # Signature avec RSA-PSS et SHA-256
    signature = private_key.sign(
        data_to_sign,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=padding.PSS.MAX_LENGTH
        ),
        hashes.SHA256()
    )
    
    print(f"[HSM] ✍️  Données signées ({len(data_to_sign)} octets)")
    
    return signature


def verify_api_key():
    """
    Vérifie la présence et la validité de l'API Key dans les headers.
    
    Returns:
        tuple: (bool, dict) - (succès, réponse d'erreur si échec)
    """
    api_key = request.headers.get('X-API-Key')
    
    if not api_key:
        return False, {
            "error": "API Key manquante",
            "message": "L'en-tête X-API-Key est requis"
        }
    
    if api_key != API_KEY:
        print(f"[HSM] ⚠️  Tentative d'accès avec API Key invalide: {api_key[:10]}...")
        return False, {
            "error": "API Key invalide",
            "message": "Authentification refusée"
        }
    
    return True, None


# Routes API REST

@app.route('/public-key', methods=['GET'])
def get_public_key():
    """
    Endpoint GET /public-key
    
    Retourne la clé publique du HSM au format PEM.
    Cette clé peut être utilisée par d'autres services pour vérifier
    les signatures produites par le HSM.
    
    Returns:
        JSON: {
            "public_key": "-----BEGIN PUBLIC KEY-----\n...",
            "format": "PEM",
            "key_size": 2048
        }
    """
    global public_key
    
    if public_key is None:
        return jsonify({
            "error": "HSM non initialisé - clé publique non disponible"
        }), 500
    
    # Sérialisation de la clé publique au format PEM
    pem_public_key = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    
    logger.info("Clé publique fournie", extra={"format": "PEM", "key_size": 2048})
    
    return jsonify({
        "public_key": pem_public_key.decode('utf-8'),
        "format": "PEM",
        "key_size": 2048,
        "algorithm": "RSA"
    }), 200


@app.route('/health', methods=['GET'])
def health_check():
    """
    Endpoint de santé pour vérifier que le service HSM est opérationnel.
    
    Returns:
        JSON: Status du service
    """
    status = {
        "service": "HSM Simulé",
        "status": "running",
        "keys_initialized": private_key is not None and public_key is not None
    }
    
    return jsonify(status), 200


@app.route('/sign', methods=['POST'])
def sign():
    """
    Endpoint POST /sign
    
    Signe des données avec la clé privée du HSM.
    Authentification requise via X-API-Key header.
    
    Request JSON:
        {
            "data": "base64_encoded_data_to_sign"
        }
    
    Returns:
        JSON: {
            "signature": "base64_encoded_signature",
            "algorithm": "RSA-PSS",
            "hash": "SHA-256"
        }
    
    Headers requis:
        X-API-Key: SECRET_HSM_KEY_POUR_CA
    """
    # Vérification de l'API Key
    is_valid, error_response = verify_api_key()
    if not is_valid:
        return jsonify(error_response), 401
    
    # Vérification de la présence des données
    if not request.json or 'data' not in request.json:
        return jsonify({
            "error": "Données manquantes",
            "message": "Le champ 'data' (base64) est requis dans le JSON"
        }), 400
    
    try:
        # Décodage des données base64
        data_b64 = request.json['data']
        data_to_sign = base64.b64decode(data_b64)
        
        # Signature des données
        signature = sign_data(data_to_sign)
        
        # Encodage de la signature en base64 pour le transport
        signature_b64 = base64.b64encode(signature).decode('utf-8')
        
        print(f"[HSM] ✅ Signature réussie (taille: {len(signature)} octets)")
        
        return jsonify({
            "signature": signature_b64,
            "algorithm": "RSA-PSS",
            "hash": "SHA-256",
            "signature_size": len(signature)
        }), 200
        
    except base64.binascii.Error:
        return jsonify({
            "error": "Erreur de décodage",
            "message": "Les données doivent être encodées en base64"
        }), 400
        
    except ValueError as e:
        return jsonify({
            "error": "Erreur de signature",
            "message": str(e)
        }), 500
        
    except Exception as e:
        print(f"[HSM] ❌ Erreur lors de la signature: {str(e)}")
        return jsonify({
            "error": "Erreur interne",
            "message": "Une erreur s'est produite lors de la signature"
        }), 500


# Initialisation et démarrage du service

if __name__ == '__main__':
    logger.info("Démarrage du Service HSM Simulé")
    
    # Génération des clés au démarrage du service
    generate_hsm_keys()
    
    logger.info("Service HSM prêt", extra={
        "host": "0.0.0.0",
        "port": 5000,
        "endpoints": ["/health", "/public-key", "/sign"]
    })
    logger.info("API Key requise pour /sign", extra={"header": "X-API-Key"})
    
    # Démarrage du serveur Flask
    app.run(host='0.0.0.0', port=5000, debug=False)  # debug=False en production
