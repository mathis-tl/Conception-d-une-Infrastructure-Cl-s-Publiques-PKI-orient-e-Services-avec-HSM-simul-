#!/usr/bin/env python3
"""
Tests Avancés - PKI SOA
=======================
Tests de performance, sécurité, résilience et charge

Auteur: Mathis TELLE
Date: 4 décembre 2025
"""

import requests
import json
import time
import concurrent.futures
import statistics
from datetime import datetime
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend

# Configuration
SERVICES = {
    "hsm": "http://localhost:5000",
    "rootca": "http://localhost:5002",
    "intermediateca": "http://localhost:5001",
    "crl": "http://localhost:5003",
    "ocsp": "http://localhost:5004"
}

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    MAGENTA = '\033[95m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def print_header(text):
    print(f"\n{Colors.BLUE}{Colors.BOLD}{'='*70}{Colors.RESET}")
    print(f"{Colors.BLUE}{Colors.BOLD}{text:^70}{Colors.RESET}")
    print(f"{Colors.BLUE}{Colors.BOLD}{'='*70}{Colors.RESET}\n")

def print_test(name, passed, details=""):
    status = f"{Colors.GREEN}✅ PASS{Colors.RESET}" if passed else f"{Colors.RED}❌ FAIL{Colors.RESET}"
    print(f"{status} | {name}")
    if details:
        print(f"     {Colors.YELLOW}→ {details}{Colors.RESET}")

def print_metric(name, value, unit="", threshold=None):
    color = Colors.CYAN
    status = ""
    if threshold:
        if value <= threshold:
            color = Colors.GREEN
            status = " ✓"
        else:
            color = Colors.RED
            status = " ✗"
    print(f"  {Colors.BOLD}{name}:{Colors.RESET} {color}{value}{unit}{status}{Colors.RESET}")

def generate_key_pair():
    """Générer une paire de clés RSA pour les tests"""
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    public_key = private_key.public_key()
    public_key_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode('utf-8')
    return public_key_pem

# ============================================================================
# TEST 1 - PERFORMANCE DES ENDPOINTS
# ============================================================================

def test_endpoint_performance():
    """Test 1: Mesurer les temps de réponse de tous les endpoints"""
    print_header("TEST 1 - PERFORMANCE DES ENDPOINTS")
    
    endpoints = [
        ("HSM Health", "GET", f"{SERVICES['hsm']}/health", None),
        ("Root CA Health", "GET", f"{SERVICES['rootca']}/health", None),
        ("Int CA Health", "GET", f"{SERVICES['intermediateca']}/health", None),
        ("CRL Health", "GET", f"{SERVICES['crl']}/health", None),
        ("OCSP Health", "GET", f"{SERVICES['ocsp']}/health", None),
        ("HSM Public Key", "GET", f"{SERVICES['hsm']}/public-key", None),
        ("Root CA Info", "GET", f"{SERVICES['rootca']}/ca-info", None),
        ("Int CA Info", "GET", f"{SERVICES['intermediateca']}/ca-info", None),
        ("CRL Stats", "GET", f"{SERVICES['crl']}/stats", None),
        ("OCSP Stats", "GET", f"{SERVICES['ocsp']}/stats", None),
    ]
    
    results = []
    threshold_ms = 100  # 100ms max acceptable
    
    for name, method, url, data in endpoints:
        times = []
        for _ in range(5):  # 5 mesures par endpoint
            start = time.time()
            try:
                if method == "GET":
                    response = requests.get(url, timeout=5)
                else:
                    response = requests.post(url, json=data, timeout=5)
                duration_ms = (time.time() - start) * 1000
                times.append(duration_ms)
            except Exception as e:
                times.append(9999)
        
        avg_time = statistics.mean(times)
        min_time = min(times)
        max_time = max(times)
        passed = avg_time <= threshold_ms
        
        print_test(
            f"{name}",
            passed,
            f"Avg: {avg_time:.2f}ms, Min: {min_time:.2f}ms, Max: {max_time:.2f}ms"
        )
        results.append(passed)
    
    return all(results)

# ============================================================================
# TEST 2 - TESTS DE CHARGE (ÉMISSION DE CERTIFICATS)
# ============================================================================

def issue_certificate_concurrent(index):
    """Émettre un certificat (pour tests parallèles)"""
    try:
        public_key_pem = generate_key_pair()
        cert_data = {
            "subject": {
                "country": "FR",
                "organization": "Load Test",
                "common_name": f"test-{index}.example.com"
            },
            "public_key_pem": public_key_pem,
            "validity_days": 365
        }
        
        start = time.time()
        response = requests.post(
            f"{SERVICES['intermediateca']}/issue-cert",
            json=cert_data,
            timeout=30
        )
        duration = time.time() - start
        
        return {
            "success": response.status_code in [200, 201],
            "duration": duration,
            "status_code": response.status_code,
            "index": index
        }
    except Exception as e:
        return {
            "success": False,
            "duration": 0,
            "status_code": 0,
            "error": str(e),
            "index": index
        }

def test_load_certificate_issuance():
    """Test 2: Émission parallèle de certificats (test de charge)"""
    print_header("TEST 2 - TEST DE CHARGE (ÉMISSION CERTIFICATS)")
    
    num_certificates = 10  # 10 certificats en parallèle
    max_workers = 5
    
    print(f"{Colors.CYAN}Configuration:{Colors.RESET}")
    print(f"  - Certificats à émettre: {num_certificates}")
    print(f"  - Workers parallèles: {max_workers}")
    print()
    
    start_time = time.time()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(issue_certificate_concurrent, i) for i in range(num_certificates)]
        results = [future.result() for future in concurrent.futures.as_completed(futures)]
    
    total_duration = time.time() - start_time
    
    # Analyse des résultats
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    
    if successful:
        durations = [r["duration"] for r in successful]
        avg_duration = statistics.mean(durations)
        min_duration = min(durations)
        max_duration = max(durations)
        throughput = len(successful) / total_duration
    else:
        avg_duration = max_duration = min_duration = 0
        throughput = 0
    
    print(f"\n{Colors.BOLD}Résultats:{Colors.RESET}")
    print_metric("Certificats émis", len(successful), f"/{num_certificates}")
    print_metric("Certificats échoués", len(failed))
    print_metric("Durée totale", f"{total_duration:.2f}", "s")
    print_metric("Temps moyen/cert", f"{avg_duration:.2f}", "s")
    print_metric("Temps min", f"{min_duration:.2f}", "s")
    print_metric("Temps max", f"{max_duration:.2f}", "s")
    print_metric("Débit", f"{throughput:.2f}", " certs/s")
    
    passed = len(successful) == num_certificates
    print_test("Test de charge", passed, f"{len(successful)}/{num_certificates} réussis")
    
    return passed

# ============================================================================
# TEST 3 - RÉSILIENCE AUX ERREURS
# ============================================================================

def test_resilience():
    """Test 3: Tester la gestion des erreurs et cas limites"""
    print_header("TEST 3 - RÉSILIENCE ET GESTION D'ERREURS")
    
    results = []
    
    # Test 3.1: Requête invalide (données manquantes)
    try:
        response = requests.post(
            f"{SERVICES['intermediateca']}/issue-cert",
            json={"invalid": "data"},
            timeout=5
        )
        passed = response.status_code == 400
        print_test(
            "Rejet données invalides",
            passed,
            f"HTTP {response.status_code} (attendu: 400)"
        )
        results.append(passed)
    except Exception as e:
        print_test("Rejet données invalides", False, str(e))
        results.append(False)
    
    # Test 3.2: Révocation avec raison invalide
    try:
        response = requests.post(
            f"{SERVICES['crl']}/revoke",
            json={"serial_number": "999999", "reason": "invalid_reason"},
            timeout=5
        )
        passed = response.status_code == 400
        print_test(
            "Rejet raison révocation invalide",
            passed,
            f"HTTP {response.status_code} (attendu: 400)"
        )
        results.append(passed)
    except Exception as e:
        print_test("Rejet raison révocation invalide", False, str(e))
        results.append(False)
    
    # Test 3.3: OCSP avec serial inexistant
    try:
        response = requests.get(
            f"{SERVICES['ocsp']}/check/999999999999999",
            timeout=5
        )
        passed = response.status_code in [200, 404]  # Peut retourner unknown ou 404
        data = response.json() if response.status_code == 200 else {}
        status = data.get('status', 'not_found')
        print_test(
            "OCSP certificat inexistant",
            passed,
            f"Status: {status}"
        )
        results.append(passed)
    except Exception as e:
        print_test("OCSP certificat inexistant", False, str(e))
        results.append(False)
    
    # Test 3.4: Endpoint inexistant (404)
    try:
        response = requests.get(
            f"{SERVICES['hsm']}/nonexistent-endpoint",
            timeout=5
        )
        passed = response.status_code == 404
        print_test(
            "Gestion endpoint inexistant",
            passed,
            f"HTTP {response.status_code} (attendu: 404)"
        )
        results.append(passed)
    except Exception as e:
        print_test("Gestion endpoint inexistant", False, str(e))
        results.append(False)
    
    # Test 3.5: Timeout handling (requête rapide)
    try:
        start = time.time()
        response = requests.get(
            f"{SERVICES['hsm']}/health",
            timeout=1  # Timeout très court
        )
        duration = time.time() - start
        passed = duration < 1.0
        print_test(
            "Réponse sous timeout",
            passed,
            f"Durée: {duration:.3f}s (< 1s)"
        )
        results.append(passed)
    except Exception as e:
        print_test("Réponse sous timeout", False, str(e))
        results.append(False)
    
    return all(results)

# ============================================================================
# TEST 4 - SÉCURITÉ DES ENDPOINTS
# ============================================================================

def test_security():
    """Test 4: Vérifier les aspects de sécurité"""
    print_header("TEST 4 - TESTS DE SÉCURITÉ")
    
    results = []
    
    # Test 4.1: CORS Headers présents
    try:
        response = requests.get(f"{SERVICES['hsm']}/health", timeout=5)
        cors_header = response.headers.get('Access-Control-Allow-Origin')
        passed = cors_header is not None
        print_test(
            "Headers CORS présents",
            passed,
            f"CORS: {cors_header or 'absent'}"
        )
        results.append(passed)
    except Exception as e:
        print_test("Headers CORS présents", False, str(e))
        results.append(False)
    
    # Test 4.2: Pas de leak d'informations sensibles dans les erreurs
    try:
        response = requests.post(
            f"{SERVICES['intermediateca']}/issue-cert",
            json={"malformed": "data"},
            timeout=5
        )
        body = response.text.lower()
        # Vérifier qu'il n'y a pas de traceback Python exposé
        has_traceback = 'traceback' in body or 'file "' in body
        passed = not has_traceback
        print_test(
            "Pas de leak traceback dans erreurs",
            passed,
            "Pas de traceback exposé" if passed else "Traceback détecté !"
        )
        results.append(passed)
    except Exception as e:
        print_test("Pas de leak traceback dans erreurs", False, str(e))
        results.append(False)
    
    # Test 4.3: Content-Type JSON correct
    try:
        response = requests.get(f"{SERVICES['hsm']}/health", timeout=5)
        content_type = response.headers.get('Content-Type', '')
        passed = 'application/json' in content_type
        print_test(
            "Content-Type JSON correct",
            passed,
            f"Content-Type: {content_type}"
        )
        results.append(passed)
    except Exception as e:
        print_test("Content-Type JSON correct", False, str(e))
        results.append(False)
    
    # Test 4.4: Taille de clé RSA >= 2048 bits
    try:
        response = requests.get(f"{SERVICES['hsm']}/public-key", timeout=5)
        data = response.json()
        key_size = data.get('key_size', 0)
        passed = key_size >= 2048
        print_test(
            "Taille de clé >= 2048 bits",
            passed,
            f"Taille: {key_size} bits"
        )
        results.append(passed)
    except Exception as e:
        print_test("Taille de clé >= 2048 bits", False, str(e))
        results.append(False)
    
    # Test 4.5: Validation des entrées (injection)
    try:
        # Tenter une injection dans le common_name
        public_key_pem = generate_key_pair()
        malicious_data = {
            "subject": {
                "country": "FR'; DROP TABLE certs; --",
                "organization": "<script>alert('xss')</script>",
                "common_name": "../../../etc/passwd"
            },
            "public_key_pem": public_key_pem,
            "validity_days": 365
        }
        response = requests.post(
            f"{SERVICES['intermediateca']}/issue-cert",
            json=malicious_data,
            timeout=10
        )
        # Le service devrait soit accepter (car ce sont des strings valides)
        # soit rejeter proprement (400), mais pas crasher (500)
        passed = response.status_code != 500
        print_test(
            "Gestion input potentiellement malveillant",
            passed,
            f"HTTP {response.status_code} (pas de crash serveur)"
        )
        results.append(passed)
    except Exception as e:
        print_test("Gestion input potentiellement malveillant", False, str(e))
        results.append(False)
    
    return all(results)

# ============================================================================
# TEST 5 - COHÉRENCE DES DONNÉES
# ============================================================================

def test_data_consistency():
    """Test 5: Vérifier la cohérence des données entre services"""
    print_header("TEST 5 - COHÉRENCE DES DONNÉES")
    
    results = []
    
    # Test 5.1: Émettre un certificat et vérifier qu'il apparaît dans les stats
    try:
        # Récupérer stats avant
        response = requests.get(f"{SERVICES['intermediateca']}/health", timeout=5)
        before_count = response.json().get('certificates_issued', 0)
        
        # Émettre un certificat
        public_key_pem = generate_key_pair()
        cert_data = {
            "subject": {
                "country": "FR",
                "organization": "Consistency Test",
                "common_name": "consistency.example.com"
            },
            "public_key_pem": public_key_pem,
            "validity_days": 365
        }
        response = requests.post(
            f"{SERVICES['intermediateca']}/issue-cert",
            json=cert_data,
            timeout=10
        )
        serial = response.json().get('serial_number')
        
        # Attendre un peu pour la propagation
        time.sleep(0.5)
        
        # Vérifier stats après
        response = requests.get(f"{SERVICES['intermediateca']}/health", timeout=5)
        after_count = response.json().get('certificates_issued', 0)
        
        passed = after_count > before_count
        print_test(
            "Compteur certificats cohérent",
            passed,
            f"Avant: {before_count}, Après: {after_count}"
        )
        results.append(passed)
        
        # Test 5.2: Vérifier que le certificat est visible dans OCSP
        if serial:
            response = requests.get(f"{SERVICES['ocsp']}/check/{serial}", timeout=5)
            passed = response.status_code == 200
            status = response.json().get('status', 'unknown') if passed else 'error'
            print_test(
                "Certificat visible dans OCSP",
                passed,
                f"Serial: {serial}, Status: {status}"
            )
            results.append(passed)
    except Exception as e:
        print_test("Tests cohérence", False, str(e))
        results.append(False)
    
    # Test 5.3: Révoquer et vérifier propagation
    try:
        if serial:
            # Révoquer
            response = requests.post(
                f"{SERVICES['crl']}/revoke",
                json={"serial_number": serial, "reason": "unspecified"},
                timeout=5
            )
            
            # Vérifier dans CRL stats
            time.sleep(0.5)
            response = requests.get(f"{SERVICES['crl']}/stats", timeout=5)
            revoked_count = response.json().get('total_revoked', 0)
            
            passed = revoked_count > 0
            print_test(
                "Révocation visible dans stats CRL",
                passed,
                f"Total révoqués: {revoked_count}"
            )
            results.append(passed)
            
            # Vérifier dans OCSP
            response = requests.get(f"{SERVICES['ocsp']}/check/{serial}", timeout=5)
            status = response.json().get('status', 'unknown')
            passed = status == 'revoked'
            print_test(
                "Révocation propagée à OCSP",
                passed,
                f"Status OCSP: {status}"
            )
            results.append(passed)
    except Exception as e:
        print_test("Tests révocation propagation", False, str(e))
        results.append(False)
    
    return all(results)

# ============================================================================
# FONCTION PRINCIPALE
# ============================================================================

def main():
    """Exécuter tous les tests avancés"""
    
    print(f"\n{Colors.BOLD}{Colors.MAGENTA}")
    print("╔════════════════════════════════════════════════════════════════════╗")
    print("║              🔬 TESTS AVANCÉS - PKI SOA                           ║")
    print("║       Performance • Charge • Sécurité • Résilience                ║")
    print("╚════════════════════════════════════════════════════════════════════╝")
    print(f"{Colors.RESET}\n")
    
    print(f"{Colors.YELLOW}📅 Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{Colors.RESET}")
    print(f"{Colors.YELLOW}🎯 Objectif: Valider la production-readiness de la PKI{Colors.RESET}\n")
    
    start_time = time.time()
    
    # Exécuter les tests
    test_results = []
    
    # Test 1: Performance
    test_results.append(("Performance Endpoints", test_endpoint_performance()))
    
    # Test 2: Charge
    test_results.append(("Test de Charge", test_load_certificate_issuance()))
    
    # Test 3: Résilience
    test_results.append(("Résilience aux Erreurs", test_resilience()))
    
    # Test 4: Sécurité
    test_results.append(("Sécurité", test_security()))
    
    # Test 5: Cohérence
    test_results.append(("Cohérence des Données", test_data_consistency()))
    
    # Résumé final
    duration = time.time() - start_time
    total_tests = len(test_results)
    passed_tests = sum(1 for _, passed in test_results if passed)
    
    print_header("RÉSUMÉ DES TESTS AVANCÉS")
    
    for test_name, passed in test_results:
        status = f"{Colors.GREEN}✅ PASS{Colors.RESET}" if passed else f"{Colors.RED}❌ FAIL{Colors.RESET}"
        print(f"{status} | {test_name}")
    
    print(f"\n{Colors.BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{Colors.RESET}\n")
    
    success_rate = (passed_tests / total_tests) * 100
    color = Colors.GREEN if success_rate == 100 else Colors.YELLOW if success_rate >= 80 else Colors.RED
    
    print(f"{Colors.BOLD}Tests réussis:{Colors.RESET} {color}{passed_tests}/{total_tests} ({success_rate:.1f}%){Colors.RESET}")
    print(f"{Colors.BOLD}Durée totale:{Colors.RESET} {duration:.2f} secondes")
    
    if success_rate == 100:
        print(f"\n{Colors.GREEN}{Colors.BOLD}🎉 TOUS LES TESTS AVANCÉS SONT PASSÉS !{Colors.RESET}")
        print(f"{Colors.GREEN}{Colors.BOLD}   PKI PRÊTE POUR LA PRODUCTION ! 🚀{Colors.RESET}\n")
        return 0
    elif success_rate >= 80:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}⚠️  Quelques tests ont échoué mais la PKI est stable.{Colors.RESET}\n")
        return 0
    else:
        print(f"\n{Colors.RED}{Colors.BOLD}⚠️  Plusieurs tests ont échoué. Vérifiez les logs.{Colors.RESET}\n")
        return 1

if __name__ == "__main__":
    exit(main())
