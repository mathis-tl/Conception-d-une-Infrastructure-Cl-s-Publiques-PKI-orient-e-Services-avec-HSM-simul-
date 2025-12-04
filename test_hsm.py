"""
Script de test pour le service HSM Simulé
==========================================
Ce script teste les différents endpoints du HSM.
"""

import requests
import base64
import json

# Configuration
HSM_URL = "http://localhost:5000"
API_KEY = "SECRET_HSM_KEY_POUR_CA"

def test_health():
    """Test de l'endpoint /health"""
    print("\n" + "="*70)
    print("TEST 1: Health Check")
    print("="*70)
    
    response = requests.get(f"{HSM_URL}/health")
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    assert response.status_code == 200, "Health check failed"
    print("✅ Health check passed")


def test_public_key():
    """Test de l'endpoint /public-key"""
    print("\n" + "="*70)
    print("TEST 2: Récupération de la clé publique")
    print("="*70)
    
    response = requests.get(f"{HSM_URL}/public-key")
    print(f"Status Code: {response.status_code}")
    
    data = response.json()
    print(f"Format: {data.get('format')}")
    print(f"Algorithm: {data.get('algorithm')}")
    print(f"Key Size: {data.get('key_size')}")
    print(f"Public Key (extrait):\n{data.get('public_key')[:100]}...")
    
    assert response.status_code == 200, "Public key retrieval failed"
    assert "BEGIN PUBLIC KEY" in data.get('public_key'), "Invalid PEM format"
    print("✅ Public key retrieved successfully")


def test_sign_success():
    """Test de signature avec API Key valide"""
    print("\n" + "="*70)
    print("TEST 3: Signature avec API Key valide")
    print("="*70)
    
    # Données à signer
    data_to_sign = b"Hello PKI World - Test de signature"
    data_b64 = base64.b64encode(data_to_sign).decode('utf-8')
    
    print(f"Données à signer: {data_to_sign.decode('utf-8')}")
    
    # Requête de signature
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": API_KEY
    }
    
    payload = {"data": data_b64}
    
    response = requests.post(f"{HSM_URL}/sign", headers=headers, json=payload)
    print(f"Status Code: {response.status_code}")
    
    data = response.json()
    print(f"Algorithm: {data.get('algorithm')}")
    print(f"Hash: {data.get('hash')}")
    print(f"Signature Size: {data.get('signature_size')} bytes")
    print(f"Signature (extrait): {data.get('signature')[:50]}...")
    
    assert response.status_code == 200, "Signature failed"
    assert data.get('signature'), "No signature returned"
    print("✅ Signature successful")
    
    return data.get('signature')


def test_sign_no_api_key():
    """Test de signature sans API Key"""
    print("\n" + "="*70)
    print("TEST 4: Signature sans API Key (doit échouer)")
    print("="*70)
    
    data_b64 = base64.b64encode(b"Test").decode('utf-8')
    
    headers = {"Content-Type": "application/json"}
    payload = {"data": data_b64}
    
    response = requests.post(f"{HSM_URL}/sign", headers=headers, json=payload)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    assert response.status_code == 401, "Should fail without API Key"
    print("✅ Correctly rejected request without API Key")


def test_sign_invalid_api_key():
    """Test de signature avec API Key invalide"""
    print("\n" + "="*70)
    print("TEST 5: Signature avec API Key invalide (doit échouer)")
    print("="*70)
    
    data_b64 = base64.b64encode(b"Test").decode('utf-8')
    
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": "WRONG_KEY_12345"
    }
    payload = {"data": data_b64}
    
    response = requests.post(f"{HSM_URL}/sign", headers=headers, json=payload)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    assert response.status_code == 401, "Should fail with invalid API Key"
    print("✅ Correctly rejected request with invalid API Key")


def test_sign_missing_data():
    """Test de signature sans données"""
    print("\n" + "="*70)
    print("TEST 6: Signature sans données (doit échouer)")
    print("="*70)
    
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": API_KEY
    }
    payload = {}
    
    response = requests.post(f"{HSM_URL}/sign", headers=headers, json=payload)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    assert response.status_code == 400, "Should fail without data"
    print("✅ Correctly rejected request without data")


if __name__ == "__main__":
    print("\n" + "🔐" * 35)
    print("SERVICE HSM - SUITE DE TESTS")
    print("🔐" * 35)
    
    try:
        test_health()
        test_public_key()
        test_sign_success()
        test_sign_no_api_key()
        test_sign_invalid_api_key()
        test_sign_missing_data()
        
        print("\n" + "="*70)
        print("✅ TOUS LES TESTS SONT PASSÉS")
        print("="*70 + "\n")
        
    except requests.exceptions.ConnectionError:
        print("\n❌ ERREUR: Impossible de se connecter au service HSM")
        print("Assurez-vous que le service est démarré avec: python hsm_service.py\n")
    except AssertionError as e:
        print(f"\n❌ TEST ÉCHOUÉ: {e}\n")
    except Exception as e:
        print(f"\n❌ ERREUR INATTENDUE: {e}\n")
