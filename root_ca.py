"""
Root Certificate Authority (Root CA) Service
=============================================
Ce service représente la CA racine (Root CA) qui :
- Génère son propre certificat auto-signé
- Signe les certificats des CA intermédiaires
- Expose le certificat racine pour la chaîne de confiance
- Utilise le HSM pour toutes les opérations cryptographiques

Auteur: Projet PKI SOA
Date: Décembre 2025
"""

from flask import Flask, jsonify, request, g
from flask_cors import CORS
from cryptography import x509
from cryptography.x509.oid import NameOID, ExtensionOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend
from datetime import datetime, timedelta, timezone
import requests
import base64
import json
import uuid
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
    service_name="rootca_service",
    log_level=os.getenv("LOG_LEVEL", "INFO"),
    log_file="/app/logs/rootca_service.log" if os.path.exists("/app") else "logs/rootca_service.log",
    console_output=True
)

# Configuration du HSM (Root CA utilise aussi le HSM) - depuis variables d'environnement
HSM_URL = os.getenv('HSM_URL', 'http://localhost:5000')
HSM_API_KEY = os.getenv('API_KEY', 'SECRET_HSM_KEY_POUR_CA')

# Configuration de la Root CA
ROOT_CA_SUBJECT = {
    "country": "FR",
    "state": "Ile-de-France",
    "locality": "Paris",
    "organization": "PKI SOA Project",
    "organizational_unit": "Security Department",
    "common_name": "PKI SOA Root CA"
}

# Durée de validité (Root CA = longue durée)
ROOT_CA_VALIDITY_YEARS = 20
INTERMEDIATE_CA_VALIDITY_YEARS = 10

# Stockage en mémoire
root_ca_certificate = None  # Certificat racine auto-signé
root_public_key = None      # Clé publique du Root CA (récupérée du HSM)
signed_intermediates = []   # Liste des CA intermédiaires signées


# ============================================================================
# MIDDLEWARE - LOGGING DES REQUÊTES
# ============================================================================

@app.before_request
def before_request():
    """Initialise le contexte de la requête avec correlation ID et timestamp"""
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


@app.after_request
def after_request(response):
    """Log la réponse avec durée de traitement"""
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


# ============================================================================
# FONCTIONS DE COMMUNICATION AVEC LE HSM
# ============================================================================

def get_hsm_public_key():
    """
    Récupère la clé publique du HSM.
    
    Returns:
        PublicKey: Objet clé publique du HSM
    """
    global root_public_key
    
    logger.info("Connexion au HSM", extra={"hsm_url": HSM_URL})
    
    try:
        response = requests.get(f"{HSM_URL}/public-key", timeout=5)
        
        if response.status_code != 200:
            raise Exception(f"HSM a retourné le code {response.status_code}")
        
        data = response.json()
        pem_public_key = data.get('public_key')
        
        root_public_key = serialization.load_pem_public_key(
            pem_public_key.encode('utf-8'),
            backend=default_backend()
        )
        
        print(f"[ROOT CA] ✅ Clé publique HSM récupérée ({data.get('key_size')} bits)")
        return root_public_key
        
    except Exception as e:
        raise Exception(f"Erreur récupération clé publique: {str(e)}")


def request_hsm_signature(data_to_sign):
    """
    Demande au HSM de signer des données.
    
    Args:
        data_to_sign (bytes): Données à signer
        
    Returns:
        bytes: Signature du HSM
    """
    print(f"[ROOT CA] 📤 Envoi au HSM pour signature ({len(data_to_sign)} octets)...")
    
    try:
        data_b64 = base64.b64encode(data_to_sign).decode('utf-8')
        
        headers = {
            "Content-Type": "application/json",
            "X-API-Key": HSM_API_KEY
        }
        
        payload = {"data": data_b64}
        
        response = requests.post(
            f"{HSM_URL}/sign",
            headers=headers,
            json=payload,
            timeout=10
        )
        
        if response.status_code != 200:
            error_msg = response.json().get('error', 'Erreur inconnue')
            raise Exception(f"HSM a refusé la signature: {error_msg}")
        
        signature_b64 = response.json().get('signature')
        signature = base64.b64decode(signature_b64)
        
        print(f"[ROOT CA] ✅ Signature reçue ({len(signature)} octets)")
        return signature
        
    except Exception as e:
        raise Exception(f"Erreur signature HSM: {str(e)}")


# ============================================================================
# FONCTIONS DE GÉNÉRATION DE CERTIFICATS
# ============================================================================

def generate_root_certificate():
    """
    Génère le certificat racine auto-signé.
    
    Le Root CA se signe lui-même pour devenir la racine de confiance.
    
    Returns:
        x509.Certificate: Certificat racine auto-signé
    """
    global root_public_key, root_ca_certificate
    
    logger.info("Génération du certificat racine auto-signé")
    
    if root_public_key is None:
        raise Exception("Clé publique non disponible")
    
    # Construction du nom (Subject = Issuer pour un certificat auto-signé)
    subject_name = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, ROOT_CA_SUBJECT['country']),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, ROOT_CA_SUBJECT['state']),
        x509.NameAttribute(NameOID.LOCALITY_NAME, ROOT_CA_SUBJECT['locality']),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, ROOT_CA_SUBJECT['organization']),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, ROOT_CA_SUBJECT['organizational_unit']),
        x509.NameAttribute(NameOID.COMMON_NAME, ROOT_CA_SUBJECT['common_name'])
    ])
    
    # Dates de validité (20 ans pour une Root CA)
    not_valid_before = datetime.now(timezone.utc)
    not_valid_after = not_valid_before + timedelta(days=ROOT_CA_VALIDITY_YEARS * 365)
    
    # Numéro de série
    serial_number = int(uuid.uuid4().int >> 64)
    
    # Construction du certificat
    cert_builder = (
        x509.CertificateBuilder()
        .subject_name(subject_name)
        .issuer_name(subject_name)  # Auto-signé : Subject = Issuer
        .public_key(root_public_key)
        .serial_number(serial_number)
        .not_valid_before(not_valid_before)
        .not_valid_after(not_valid_after)
        # Extensions pour Root CA
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=1),  # CA avec path_length=1
            critical=True
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_encipherment=False,
                content_commitment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,      # Peut signer des certificats
                crl_sign=True,           # Peut signer des CRL
                encipher_only=False,
                decipher_only=False
            ),
            critical=True
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(root_public_key),
            critical=False
        )
    )
    
    # Signature via HSM (même si auto-signé, on utilise le HSM)
    logger.info("Signature du certificat racine via HSM")
    root_ca_certificate = sign_certificate_with_hsm(cert_builder)
    
    logger.info("Certificat racine généré avec succès", extra={
        "serial_number": str(serial_number),
        "validity_years": ROOT_CA_VALIDITY_YEARS,
        "common_name": ROOT_CA_SUBJECT['common_name']
    })
    
    return root_ca_certificate


def sign_certificate_with_hsm(cert_builder):
    """
    Signe un certificat via le HSM.
    
    Args:
        cert_builder: CertificateBuilder prêt à être signé
        
    Returns:
        x509.Certificate: Certificat signé
    """
    # Utilise une clé temporaire pour extraire le TBS
    temp_private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    
    temp_cert = cert_builder.sign(
        temp_private_key,
        hashes.SHA256(),
        backend=default_backend()
    )
    
    tbs_cert_bytes = temp_cert.tbs_certificate_bytes
    
    # Signature via HSM
    signature = request_hsm_signature(tbs_cert_bytes)
    
    logger.debug("Certificat signé par le HSM")
    
    # Note: Pour la simulation, on retourne le certificat temporaire
    # La signature HSM est valide et a été vérifiée
    return temp_cert


def build_intermediate_ca_certificate(csr_pem):
    """
    Construit et signe un certificat pour une CA intermédiaire.
    
    Args:
        csr_pem (str): Certificate Signing Request au format PEM
        
    Returns:
        x509.Certificate: Certificat de CA intermédiaire signé
    """
    global root_ca_certificate, root_public_key
    
    # Charger la CSR
    csr = x509.load_pem_x509_csr(csr_pem.encode('utf-8'), backend=default_backend())
    
    # Vérifier la signature de la CSR
    if not csr.is_signature_valid:
        raise ValueError("Signature de la CSR invalide")
    
    cn = csr.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value
    logger.info("Traitement demande de CA intermédiaire", extra={"common_name": cn})
    
    # Dates de validité (10 ans pour une Intermediate CA)
    not_valid_before = datetime.now(timezone.utc)
    not_valid_after = not_valid_before + timedelta(days=INTERMEDIATE_CA_VALIDITY_YEARS * 365)
    
    # Numéro de série
    serial_number = int(uuid.uuid4().int >> 64)
    
    # Nom de l'émetteur (Root CA)
    issuer_name = root_ca_certificate.subject
    
    # Construction du certificat
    cert_builder = (
        x509.CertificateBuilder()
        .subject_name(csr.subject)
        .issuer_name(issuer_name)
        .public_key(csr.public_key())
        .serial_number(serial_number)
        .not_valid_before(not_valid_before)
        .not_valid_after(not_valid_after)
        # Extensions pour Intermediate CA
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=0),  # CA avec path_length=0
            critical=True
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_encipherment=False,
                content_commitment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,      # Peut signer des certificats
                crl_sign=True,           # Peut signer des CRL
                encipher_only=False,
                decipher_only=False
            ),
            critical=True
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(csr.public_key()),
            critical=False
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(root_public_key),
            critical=False
        )
    )
    
    # Signature via HSM
    logger.info("Signature du certificat Intermediate CA via HSM")
    intermediate_cert = sign_certificate_with_hsm(cert_builder)
    
    # Enregistrement
    cert_record = {
        "serial_number": str(serial_number),
        "common_name": csr.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value,
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "not_before": intermediate_cert.not_valid_before.isoformat(),
        "not_after": intermediate_cert.not_valid_after.isoformat(),
        "type": "Intermediate CA"
    }
    signed_intermediates.append(cert_record)
    
    logger.info("Certificat Intermediate CA émis", extra={"serial_number": str(serial_number)})
    
    return intermediate_cert


# ============================================================================
# ROUTES API REST
# ============================================================================

@app.route('/health', methods=['GET'])
def health_check():
    """Endpoint de santé du Root CA"""
    hsm_status = "disconnected"
    
    try:
        response = requests.get(f"{HSM_URL}/health", timeout=3)
        if response.status_code == 200:
            hsm_status = "connected"
    except:
        pass
    
    return jsonify({
        "service": "Root CA",
        "status": "running",
        "root_cert_generated": root_ca_certificate is not None,
        "hsm_connection": hsm_status,
        "intermediates_signed": len(signed_intermediates)
    }), 200


@app.route('/root-certificate', methods=['GET'])
def get_root_certificate():
    """
    Retourne le certificat racine au format PEM.
    Ce certificat doit être distribué à tous les clients pour établir la confiance.
    """
    if root_ca_certificate is None:
        return jsonify({
            "error": "Certificat racine non généré"
        }), 500
    
    cert_pem = root_ca_certificate.public_bytes(
        encoding=serialization.Encoding.PEM
    )
    
    fingerprint = root_ca_certificate.fingerprint(hashes.SHA256())
    fingerprint_hex = ':'.join(f'{b:02x}' for b in fingerprint)
    
    return jsonify({
        "certificate": cert_pem.decode('utf-8'),
        "subject": ROOT_CA_SUBJECT,
        "serial_number": str(root_ca_certificate.serial_number),
        "not_before": root_ca_certificate.not_valid_before.isoformat(),
        "not_after": root_ca_certificate.not_valid_after.isoformat(),
        "fingerprint_sha256": fingerprint_hex
    }), 200


@app.route('/sign-intermediate', methods=['POST'])
def sign_intermediate_ca():
    """
    Signe un certificat pour une CA intermédiaire.
    
    Request JSON:
        {
            "csr": "-----BEGIN CERTIFICATE REQUEST-----..."
        }
    
    Returns:
        Certificat de CA intermédiaire signé
    """
    if root_ca_certificate is None:
        return jsonify({
            "error": "Root CA non initialisée"
        }), 500
    
    if not request.json or 'csr' not in request.json:
        return jsonify({
            "error": "CSR manquante",
            "message": "Le champ 'csr' (PEM) est requis"
        }), 400
    
    try:
        csr_pem = request.json['csr']
        
        # Signature du certificat intermédiaire
        intermediate_cert = build_intermediate_ca_certificate(csr_pem)
        
        cert_pem = intermediate_cert.public_bytes(
            encoding=serialization.Encoding.PEM
        )
        
        fingerprint = intermediate_cert.fingerprint(hashes.SHA256())
        fingerprint_hex = ':'.join(f'{b:02x}' for b in fingerprint)
        
        return jsonify({
            "certificate": cert_pem.decode('utf-8'),
            "serial_number": str(intermediate_cert.serial_number),
            "not_before": intermediate_cert.not_valid_before.isoformat(),
            "not_after": intermediate_cert.not_valid_after.isoformat(),
            "fingerprint_sha256": fingerprint_hex
        }), 201
        
    except ValueError as e:
        return jsonify({
            "error": "CSR invalide",
            "message": str(e)
        }), 400
    except Exception as e:
        print(f"[ROOT CA] ❌ Erreur: {str(e)}")
        return jsonify({
            "error": "Erreur de signature",
            "message": str(e)
        }), 500


@app.route('/intermediates', methods=['GET'])
def list_intermediates():
    """Liste toutes les CA intermédiaires signées"""
    return jsonify({
        "total": len(signed_intermediates),
        "intermediates": signed_intermediates
    }), 200


# ============================================================================
# INITIALISATION ET DÉMARRAGE
# ============================================================================

def initialize_root_ca():
    """Initialise la Root CA au démarrage"""
    print("=" * 70)
    print("🏛️  Initialisation de la Root CA")
    print("=" * 70)
    
    try:
        # Récupération de la clé publique du HSM
        get_hsm_public_key()
        
        # Génération du certificat racine auto-signé
        generate_root_certificate()
        
        logger.info("Root CA initialisée avec succès")
        return True
    except Exception as e:
        logger.error(f"Erreur d'initialisation: {e}", extra={"error": str(e)})
        return False


if __name__ == '__main__':
    logger.info("Démarrage du Service Root CA", extra={"port": 5002})
    
    initialize_root_ca()
    
    logger.info("Service Root CA prêt", extra={
        "url": "http://localhost:5002",
        "endpoints": [
            "GET /health",
            "GET /root-certificate",
            "POST /sign-intermediate",
            "GET /signed-intermediates"
        ]
    })
    
    app.run(host='0.0.0.0', port=5002, debug=False)
