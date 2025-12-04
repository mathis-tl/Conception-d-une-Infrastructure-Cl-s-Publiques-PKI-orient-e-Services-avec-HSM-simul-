"""
Exemple d'utilisation de la PKI
================================
Ce script montre comment un client utiliserait la PKI pour obtenir un certificat.
"""

from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.backends import default_backend
from cryptography import x509
import requests
import json

# Configuration
CA_URL = "http://localhost:5001"

def main():
    print("\n" + "="*70)
    print("🎓 EXEMPLE D'UTILISATION DE LA PKI")
    print("="*70)
    
    # ÉTAPE 1: Générer une paire de clés
    print("\n📌 ÉTAPE 1: Génération d'une paire de clés utilisateur")
    print("-" * 70)
    
    print("Génération d'une paire de clés RSA 2048 bits...")
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    
    public_key = private_key.public_key()
    print("✅ Clés générées")
    
    # Sauvegarder la clé privée (à protéger!)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )
    
    with open('user_private_key.pem', 'wb') as f:
        f.write(private_pem)
    print("💾 Clé privée sauvegardée: user_private_key.pem")
    
    # Préparer la clé publique pour la CA
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    print("📤 Clé publique préparée pour envoi à la CA")
    
    # ÉTAPE 2: Demander un certificat à la CA
    print("\n📌 ÉTAPE 2: Demande de certificat à la CA")
    print("-" * 70)
    
    subject_info = {
        "common_name": "user@mydomain.com",
        "organization": "My Organization",
        "country": "FR",
        "state": "Ile-de-France",
        "locality": "Paris"
    }
    
    print(f"Demande de certificat pour: {subject_info['common_name']}")
    
    payload = {
        "subject": subject_info,
        "public_key_pem": public_pem.decode('utf-8'),
        "validity_days": 365
    }
    
    print("Envoi de la requête à la CA...")
    response = requests.post(f"{CA_URL}/issue-cert", json=payload)
    
    if response.status_code != 201:
        print(f"❌ Erreur: {response.json()}")
        return
    
    data = response.json()
    print(f"✅ Certificat reçu!")
    print(f"   Serial Number: {data['serial_number']}")
    print(f"   Valide de {data['not_before']} à {data['not_after']}")
    
    # ÉTAPE 3: Sauvegarder le certificat
    print("\n📌 ÉTAPE 3: Sauvegarde du certificat")
    print("-" * 70)
    
    cert_pem = data['certificate']
    
    with open('user_certificate.pem', 'w') as f:
        f.write(cert_pem)
    print("💾 Certificat sauvegardé: user_certificate.pem")
    
    # ÉTAPE 4: Vérifier le certificat
    print("\n📌 ÉTAPE 4: Vérification du certificat")
    print("-" * 70)
    
    cert = x509.load_pem_x509_certificate(
        cert_pem.encode('utf-8'),
        backend=default_backend()
    )
    
    print(f"Subject: {cert.subject.rfc4514_string()}")
    print(f"Issuer: {cert.issuer.rfc4514_string()}")
    print(f"Serial: {cert.serial_number}")
    print(f"Not Before: {cert.not_valid_before_utc}")
    print(f"Not After: {cert.not_valid_after_utc}")
    
    # Vérifier les extensions
    print("\nExtensions:")
    for ext in cert.extensions:
        print(f"  - {ext.oid._name}: {ext.critical and 'CRITIQUE' or 'Non-critique'}")
    
    # Calculer le fingerprint
    fingerprint = cert.fingerprint(hashes.SHA256())
    fingerprint_hex = ':'.join(f'{b:02x}' for b in fingerprint)
    print(f"\nFingerprint SHA-256:")
    print(f"  {fingerprint_hex}")
    
    # ÉTAPE 5: Créer un bundle (clé + certificat)
    print("\n📌 ÉTAPE 5: Création d'un bundle complet")
    print("-" * 70)
    
    with open('user_bundle.pem', 'w') as f:
        f.write(cert_pem)
        f.write('\n')
        f.write(private_pem.decode('utf-8'))
    
    print("💾 Bundle sauvegardé: user_bundle.pem")
    print("   (contient clé privée + certificat)")
    
    # RÉCAPITULATIF
    print("\n" + "="*70)
    print("✅ PROCESSUS TERMINÉ AVEC SUCCÈS")
    print("="*70)
    
    print("\n📁 Fichiers créés:")
    print("   - user_private_key.pem  : Clé privée (à PROTÉGER)")
    print("   - user_certificate.pem  : Certificat signé par la CA")
    print("   - user_bundle.pem       : Bundle complet")
    
    print("\n💡 Utilisation possible:")
    print("   - Serveur HTTPS (avec le bundle)")
    print("   - Authentification client TLS")
    print("   - Signature de documents")
    print("   - Chiffrement de données")
    
    print("\n🔒 RAPPEL SÉCURITÉ:")
    print("   ⚠️  La clé privée doit rester SECRÈTE")
    print("   ⚠️  Le certificat peut être partagé publiquement")
    print()


if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.ConnectionError:
        print("\n❌ ERREUR: Impossible de se connecter à la CA")
        print("Assurez-vous que:")
        print("  1. Le HSM est démarré: python hsm_service.py")
        print("  2. La CA est démarrée: python intermediate_ca.py\n")
    except Exception as e:
        print(f"\n❌ ERREUR: {e}\n")
        import traceback
        traceback.print_exc()
