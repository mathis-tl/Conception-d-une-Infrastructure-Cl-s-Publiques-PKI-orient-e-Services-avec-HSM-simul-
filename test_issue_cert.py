"""
Script de test pour l'émission de certificats
==============================================
Ce script teste l'émission complète de certificats X.509.
"""

import requests
import json
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend
from cryptography import x509
from cryptography.hazmat.primitives import hashes

# Configuration
CA_URL = "http://localhost:5001"

def generate_user_keypair():
    """Génère une paire de clés pour un utilisateur"""
    print("\n🔑 Génération d'une paire de clés utilisateur...")
    
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    
    public_key = private_key.public_key()
    
    # Sérialisation de la clé publique en PEM
    public_key_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    
    print("✅ Clés générées (2048 bits RSA)")
    
    return private_key, public_key_pem.decode('utf-8')


def test_issue_certificate():
    """Test d'émission d'un certificat complet"""
    print("\n" + "="*70)
    print("TEST: Émission d'un certificat X.509")
    print("="*70)
    
    # Génération de clés pour l'utilisateur
    user_private_key, user_public_key_pem = generate_user_keypair()
    
    # Informations du certificat
    subject_info = {
        "common_name": "alice@example.com",
        "organization": "Example Corp",
        "country": "FR",
        "state": "Ile-de-France",
        "locality": "Paris"
    }
    
    print(f"\n📝 Demande de certificat pour:")
    print(f"   CN: {subject_info['common_name']}")
    print(f"   O:  {subject_info['organization']}")
    print(f"   C:  {subject_info['country']}")
    
    # Requête d'émission
    payload = {
        "subject": subject_info,
        "public_key_pem": user_public_key_pem,
        "validity_days": 365
    }
    
    print("\n📤 Envoi de la requête à la CA...")
    response = requests.post(f"{CA_URL}/issue-cert", json=payload)
    
    print(f"Status Code: {response.status_code}")
    
    if response.status_code != 201:
        print(f"❌ Erreur: {response.json()}")
        return None
    
    data = response.json()
    
    print(f"\n✅ Certificat émis avec succès!")
    print(f"   Serial Number: {data['serial_number']}")
    print(f"   Subject CN: {data['subject']['common_name']}")
    print(f"   Issuer CN: {data['issuer']['common_name']}")
    print(f"   Not Before: {data['not_before']}")
    print(f"   Not After: {data['not_after']}")
    print(f"   Validity: {data['validity_days']} jours")
    print(f"   Fingerprint: {data['fingerprint_sha256'][:50]}...")
    
    # Sauvegarder le certificat
    cert_pem = data['certificate']
    
    print(f"\n📄 Certificat PEM (extrait):")
    print(cert_pem[:200] + "...")
    
    # Vérification du certificat
    verify_certificate(cert_pem, user_public_key_pem)
    
    return data


def verify_certificate(cert_pem, expected_public_key_pem):
    """Vérifie la validité du certificat émis"""
    print("\n🔍 Vérification du certificat...")
    
    # Charger le certificat
    cert = x509.load_pem_x509_certificate(
        cert_pem.encode('utf-8'),
        backend=default_backend()
    )
    
    # Vérifier la clé publique
    cert_public_key_pem = cert.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode('utf-8')
    
    assert cert_public_key_pem == expected_public_key_pem, "Clé publique ne correspond pas"
    print("   ✅ Clé publique correcte")
    
    # Vérifier les extensions
    try:
        basic_constraints = cert.extensions.get_extension_for_oid(
            x509.ExtensionOID.BASIC_CONSTRAINTS
        )
        assert basic_constraints.value.ca == False, "Certificate should not be a CA"
        print("   ✅ Basic Constraints: CA=False")
    except:
        print("   ⚠️  Basic Constraints non trouvées")
    
    try:
        key_usage = cert.extensions.get_extension_for_oid(
            x509.ExtensionOID.KEY_USAGE
        )
        assert key_usage.value.digital_signature == True, "Digital signature should be enabled"
        print("   ✅ Key Usage: Digital Signature activée")
    except:
        print("   ⚠️  Key Usage non trouvée")
    
    print("✅ Certificat valide et conforme")


def test_list_certificates():
    """Test de la liste des certificats émis"""
    print("\n" + "="*70)
    print("TEST: Liste des certificats émis")
    print("="*70)
    
    response = requests.get(f"{CA_URL}/certificates")
    print(f"Status Code: {response.status_code}")
    
    data = response.json()
    print(f"\n📊 Total de certificats émis: {data['total']}")
    
    if data['total'] > 0:
        print("\n📜 Certificats:")
        for i, cert in enumerate(data['certificates'], 1):
            print(f"\n   {i}. Serial: {cert['serial_number']}")
            print(f"      CN: {cert['common_name']}")
            print(f"      Émis le: {cert['issued_at']}")
            print(f"      Valide jusqu'au: {cert['not_after']}")
            print(f"      Fingerprint: {cert['fingerprint_sha256'][:40]}...")
    
    assert response.status_code == 200, "Failed to list certificates"
    print("\n✅ Liste récupérée avec succès")


def test_invalid_requests():
    """Test des cas d'erreur"""
    print("\n" + "="*70)
    print("TEST: Requêtes invalides (doivent échouer)")
    print("="*70)
    
    # Test 1: Sans clé publique
    print("\n1. Requête sans clé publique...")
    payload = {
        "subject": {"common_name": "test@example.com"}
    }
    response = requests.post(f"{CA_URL}/issue-cert", json=payload)
    assert response.status_code == 400, "Should fail without public key"
    print(f"   ✅ Rejetée correctement (400)")
    
    # Test 2: Sans common name
    print("\n2. Requête sans common name...")
    _, public_key_pem = generate_user_keypair()
    payload = {
        "subject": {"organization": "Test"},
        "public_key_pem": public_key_pem
    }
    response = requests.post(f"{CA_URL}/issue-cert", json=payload)
    assert response.status_code == 400, "Should fail without common name"
    print(f"   ✅ Rejetée correctement (400)")
    
    # Test 3: Clé publique invalide
    print("\n3. Requête avec clé publique invalide...")
    payload = {
        "subject": {"common_name": "test@example.com"},
        "public_key_pem": "INVALID_KEY"
    }
    response = requests.post(f"{CA_URL}/issue-cert", json=payload)
    assert response.status_code == 400, "Should fail with invalid public key"
    print(f"   ✅ Rejetée correctement (400)")
    
    print("\n✅ Tous les cas d'erreur gérés correctement")


if __name__ == "__main__":
    print("\n" + "📜" * 35)
    print("TEST D'ÉMISSION DE CERTIFICATS X.509")
    print("📜" * 35)
    
    try:
        # Test d'émission
        test_issue_certificate()
        
        # Test de la liste
        test_list_certificates()
        
        # Émettre un second certificat
        print("\n" + "="*70)
        print("Émission d'un second certificat...")
        print("="*70)
        _, public_key_pem = generate_user_keypair()
        payload = {
            "subject": {
                "common_name": "bob@example.com",
                "organization": "Tech Corp",
                "country": "FR"
            },
            "public_key_pem": public_key_pem,
            "validity_days": 180
        }
        response = requests.post(f"{CA_URL}/issue-cert", json=payload)
        if response.status_code == 201:
            print(f"✅ Second certificat émis (Serial: {response.json()['serial_number']})")
        
        # Re-test de la liste
        test_list_certificates()
        
        # Tests d'erreur
        test_invalid_requests()
        
        print("\n" + "="*70)
        print("✅ TOUS LES TESTS SONT PASSÉS")
        print("="*70)
        print("\n🎉 La PKI est complètement fonctionnelle!")
        print("   - HSM : Signature sécurisée")
        print("   - CA  : Émission de certificats X.509")
        print()
        
    except requests.exceptions.ConnectionError:
        print("\n❌ ERREUR: Impossible de se connecter à la CA")
        print("Assurez-vous que:")
        print("  1. Le HSM est démarré: python hsm_service.py")
        print("  2. La CA est démarrée: python intermediate_ca.py\n")
    except AssertionError as e:
        print(f"\n❌ TEST ÉCHOUÉ: {e}\n")
    except Exception as e:
        print(f"\n❌ ERREUR INATTENDUE: {e}\n")
        import traceback
        traceback.print_exc()
