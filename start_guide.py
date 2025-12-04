"""
Guide de Démarrage Rapide - PKI SOA
====================================

Ce script vous guide pour démarrer et tester la PKI.
"""

import subprocess
import time
import requests
import sys

def print_header(title):
    """Affiche un en-tête formaté"""
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def check_service(url, name):
    """Vérifie qu'un service est accessible"""
    try:
        response = requests.get(url, timeout=2)
        if response.status_code == 200:
            print(f"✅ {name} est accessible sur {url}")
            return True
    except:
        pass
    print(f"❌ {name} n'est pas accessible sur {url}")
    return False


def main():
    print_header("🔐 PKI SOA - Guide de Démarrage Rapide")
    
    print("\n📋 Étapes:")
    print("1. Installer les dépendances")
    print("2. Démarrer le HSM (Terminal 1)")
    print("3. Démarrer la CA (Terminal 2)")
    print("4. Tester les services")
    
    print_header("Étape 1: Installation des dépendances")
    print("\nCommande à exécuter:")
    print("  pip install -r requirements.txt")
    
    response = input("\nDépendances installées? (o/n): ")
    if response.lower() != 'o':
        print("\n⚠️  Installez d'abord les dépendances:")
        print("  pip install -r requirements.txt")
        return
    
    print_header("Étape 2: Démarrage du HSM")
    print("\n📌 IMPORTANT: Ouvrez un NOUVEAU TERMINAL et exécutez:")
    print("\n  cd '/Users/mathistelle/Project SW'")
    print("  python hsm_service.py")
    
    input("\n⏸️  Appuyez sur ENTRÉE une fois le HSM démarré...")
    
    # Vérification du HSM
    if not check_service("http://localhost:5000/health", "HSM"):
        print("\n⚠️  Le HSM ne répond pas. Vérifiez qu'il est bien démarré.")
        return
    
    print_header("Étape 3: Démarrage de la CA")
    print("\n📌 IMPORTANT: Ouvrez un AUTRE NOUVEAU TERMINAL et exécutez:")
    print("\n  cd '/Users/mathistelle/Project SW'")
    print("  python intermediate_ca.py")
    
    input("\n⏸️  Appuyez sur ENTRÉE une fois la CA démarrée...")
    
    # Vérification de la CA
    if not check_service("http://localhost:5001/health", "CA"):
        print("\n⚠️  La CA ne répond pas. Vérifiez qu'elle est bien démarrée.")
        return
    
    print_header("Étape 4: Tests")
    print("\n🧪 Vous pouvez maintenant tester les services:")
    print("\n  # Tester le HSM")
    print("  python test_hsm.py")
    print("\n  # Tester la CA")
    print("  python test_ca.py")
    
    print_header("✅ Configuration Terminée!")
    print("\n📊 État des services:")
    check_service("http://localhost:5000/health", "HSM (Port 5000)")
    check_service("http://localhost:5001/health", "CA (Port 5001)")
    
    print("\n🎯 Prochaine étape:")
    print("  Implémentation de l'émission de certificats (/issue-cert)")
    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Arrêt du guide")
    except Exception as e:
        print(f"\n❌ Erreur: {e}")
