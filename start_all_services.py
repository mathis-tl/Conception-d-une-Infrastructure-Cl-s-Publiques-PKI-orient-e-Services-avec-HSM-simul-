#!/usr/bin/env python3
"""
Orchestrateur PKI SOA
=====================
Script pour démarrer tous les services de la PKI dans l'ordre correct.

Usage:
    python start_all_services.py
"""

import subprocess
import time
import sys
import os
import requests

# Configuration
SERVICES = [
    {
        "name": "HSM Simulé",
        "script": "hsm_service.py",
        "port": 5000,
        "health_url": "http://localhost:5000/health",
        "wait_time": 3
    },
    {
        "name": "Root CA",
        "script": "root_ca.py",
        "port": 5002,
        "health_url": "http://localhost:5002/health",
        "wait_time": 4
    },
    {
        "name": "Intermediate CA",
        "script": "intermediate_ca.py",
        "port": 5001,
        "health_url": "http://localhost:5001/health",
        "wait_time": 4
    },
    {
        "name": "CRL Service",
        "script": "crl_service.py",
        "port": 5003,
        "health_url": "http://localhost:5003/health",
        "wait_time": 3
    },
    {
        "name": "OCSP Service",
        "script": "ocsp_service.py",
        "port": 5004,
        "health_url": "http://localhost:5004/health",
        "wait_time": 3
    }
]


def print_header(text):
    """Affiche un en-tête formaté"""
    print("\n" + "=" * 70)
    print(text)
    print("=" * 70)


def check_service_running(port):
    """Vérifie si un service tourne déjà sur le port"""
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('localhost', port))
    sock.close()
    return result == 0


def wait_for_service(health_url, timeout=30):
    """Attend qu'un service soit prêt"""
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            response = requests.get(health_url, timeout=2)
            if response.status_code == 200:
                return True
        except:
            pass
        time.sleep(1)
        print(".", end="", flush=True)
    
    return False


def start_service(service_info):
    """Démarre un service"""
    name = service_info["name"]
    script = service_info["script"]
    port = service_info["port"]
    health_url = service_info["health_url"]
    wait_time = service_info["wait_time"]
    
    print(f"\n🚀 Démarrage : {name} (Port {port})")
    print(f"   Script: {script}")
    
    # Vérifier si le port est déjà utilisé
    if check_service_running(port):
        print(f"   ⚠️  ATTENTION: Le port {port} est déjà utilisé!")
        print(f"   Le service {name} est peut-être déjà démarré.")
        return None
    
    # Démarrer le service en arrière-plan
    try:
        process = subprocess.Popen(
            [sys.executable, script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=os.getcwd()
        )
        
        print(f"   ⏳ Attente du démarrage", end="", flush=True)
        time.sleep(wait_time)
        
        # Vérifier que le service répond
        if wait_for_service(health_url, timeout=15):
            print(f"\n   ✅ {name} opérationnel!")
            return process
        else:
            print(f"\n   ❌ {name} ne répond pas au health check")
            process.kill()
            return None
            
    except Exception as e:
        print(f"\n   ❌ Erreur lors du démarrage: {e}")
        return None


def stop_all_services(processes):
    """Arrête tous les services démarrés"""
    print_header("🛑 Arrêt de tous les services")
    
    for name, process in processes.items():
        if process:
            print(f"Arrêt de {name}...")
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
    
    print("✅ Tous les services sont arrêtés")


def main():
    """Fonction principale"""
    print_header("🔐 DÉMARRAGE DE LA PKI SOA COMPLÈTE")
    
    print("\n📋 Services à démarrer:")
    for i, service in enumerate(SERVICES, 1):
        print(f"   {i}. {service['name']} (Port {service['port']})")
    
    input("\n⏸️  Appuyez sur ENTRÉE pour commencer...")
    
    processes = {}
    
    try:
        # Démarrer chaque service dans l'ordre
        for service in SERVICES:
            process = start_service(service)
            processes[service["name"]] = process
            
            if process is None:
                print(f"\n❌ Impossible de démarrer {service['name']}")
                print("Arrêt des services déjà démarrés...")
                stop_all_services(processes)
                return
        
        # Résumé
        print_header("✅ TOUS LES SERVICES SONT DÉMARRÉS")
        
        print("\n📊 État des services:")
        for service in SERVICES:
            name = service["name"]
            port = service["port"]
            url = service["health_url"]
            
            try:
                response = requests.get(url, timeout=2)
                status = "🟢 En ligne" if response.status_code == 200 else "🔴 Erreur"
            except:
                status = "🔴 Hors ligne"
            
            print(f"   {name:20} (Port {port}) : {status}")
        
        print("\n🌐 URLs des services:")
        for service in SERVICES:
            print(f"   {service['name']:20} : http://localhost:{service['port']}")
        
        print("\n" + "=" * 70)
        print("💡 La PKI est maintenant opérationnelle!")
        print("")
        print("📝 Pour tester:")
        print("   python test_hsm.py")
        print("   python test_ca.py")
        print("   python test_issue_cert.py")
        print("   python example_client.py")
        print("")
        print("🛑 Pour arrêter tous les services:")
        print("   Appuyez sur Ctrl+C dans ce terminal")
        print("=" * 70)
        
        # Attendre Ctrl+C
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n\n⚠️  Interruption détectée (Ctrl+C)")
    
    finally:
        stop_all_services(processes)
    
    print("\n👋 PKI SOA arrêtée proprement\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ ERREUR CRITIQUE: {e}\n")
        sys.exit(1)
