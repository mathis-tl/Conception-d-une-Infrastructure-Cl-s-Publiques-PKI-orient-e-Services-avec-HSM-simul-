"""
Script de test pour l'Intermediate CA
======================================
Ce script teste la connexion entre la CA et le HSM.
"""

import requests
import json

# Configuration
CA_URL = "http://localhost:5001"
HSM_URL = "http://localhost:5000"

def test_hsm_running():
    """Vérifie que le HSM est démarré"""
    print("\n" + "="*70)
    print("TEST 1: Vérification du HSM")
    print("="*70)
    
    try:
        response = requests.get(f"{HSM_URL}/health", timeout=3)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        
        assert response.status_code == 200, "HSM not running"
        print("✅ HSM is running")
        return True
    except requests.exceptions.ConnectionError:
        print("❌ HSM n'est pas démarré!")
        print("   Démarrez-le avec: python hsm_service.py")
        return False


def test_ca_health():
    """Test de l'endpoint /health de la CA"""
    print("\n" + "="*70)
    print("TEST 2: Health Check de la CA")
    print("="*70)
    
    response = requests.get(f"{CA_URL}/health")
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    data = response.json()
    assert response.status_code == 200, "CA health check failed"
    assert data.get('hsm_connection') == 'connected', "HSM not connected"
    assert data.get('ca_initialized') == True, "CA not initialized"
    
    print("✅ CA health check passed")


def test_ca_info():
    """Test de l'endpoint /ca-info"""
    print("\n" + "="*70)
    print("TEST 3: Informations de la CA")
    print("="*70)
    
    response = requests.get(f"{CA_URL}/ca-info")
    print(f"Status Code: {response.status_code}")
    
    data = response.json()
    print(f"CA Subject: {json.dumps(data.get('ca_subject'), indent=2)}")
    print(f"Certificates Issued: {data.get('certificates_issued')}")
    print(f"HSM URL: {data.get('hsm_url')}")
    print(f"Public Key (extrait):\n{data.get('public_key')[:100]}...")
    
    assert response.status_code == 200, "CA info retrieval failed"
    assert "BEGIN PUBLIC KEY" in data.get('public_key'), "Invalid PEM format"
    
    print("✅ CA info retrieved successfully")


if __name__ == "__main__":
    print("\n" + "📜" * 35)
    print("INTERMEDIATE CA - SUITE DE TESTS")
    print("📜" * 35)
    
    try:
        # Vérifier que le HSM est démarré d'abord
        if not test_hsm_running():
            print("\n⚠️  Démarrez d'abord le HSM avec: python hsm_service.py")
            exit(1)
        
        test_ca_health()
        test_ca_info()
        
        print("\n" + "="*70)
        print("✅ TOUS LES TESTS SONT PASSÉS")
        print("="*70)
        print("\n💡 La CA est prête à émettre des certificats!")
        print("   Prochaine étape: Implémentation de /issue-cert\n")
        
    except requests.exceptions.ConnectionError:
        print("\n❌ ERREUR: Impossible de se connecter à la CA")
        print("Assurez-vous que la CA est démarrée avec: python intermediate_ca.py\n")
    except AssertionError as e:
        print(f"\n❌ TEST ÉCHOUÉ: {e}\n")
    except Exception as e:
        print(f"\n❌ ERREUR INATTENDUE: {e}\n")
