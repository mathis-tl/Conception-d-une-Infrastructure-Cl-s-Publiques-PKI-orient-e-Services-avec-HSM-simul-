#!/bin/bash
# Script de démonstration PKI SOA
# Usage: ./demo_video.sh

# Couleurs
BLUE='\033[1;34m'
GREEN='\033[1;32m'
NC='\033[0m' # No Color

echo -e "${BLUE}╔════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   PKI SOA - Démonstration Complète    ║${NC}"
echo -e "${BLUE}╔════════════════════════════════════════╗${NC}"

# 1️⃣ Structure du projet
echo -e "\n${GREEN}1. Structure du projet${NC}"
ls -1

# 2️⃣ Services Docker
echo -e "\n${GREEN}2. État des services Docker${NC}"
docker-compose ps

# 3️⃣ Logs JSON
echo -e "\n${GREEN}3. Logs JSON structurés (HSM)${NC}"
docker logs pki_hsm --tail 10

# 4️⃣ Health checks
echo -e "\n${GREEN}4. Health checks - Tous les services${NC}"
echo "HSM (5000):"
curl http://localhost:5000/health
echo -e "\nIntermediate CA (5001):"
curl http://localhost:5001/health
echo -e "\nRoot CA (5002):"
curl http://localhost:5002/health
echo -e "\nCRL (5003):"
curl http://localhost:5003/health
echo -e "\nOCSP (5004):"
curl http://localhost:5004/health

# 5️⃣ Statistiques
echo -e "\n${GREEN}5. Statistiques CRL${NC}"
curl http://localhost:5003/stats

echo -e "\n${GREEN}5. Statistiques OCSP${NC}"
curl http://localhost:5004/stats

# 6️⃣ Révocation
echo -e "\n${GREEN}6. Révocation d'un certificat${NC}"
curl -X POST http://localhost:5003/revoke \
  -H "Content-Type: application/json" \
  -d '{"serial_number": "99999999999999999999", "reason": "unspecified"}'

# 7️⃣ OCSP
echo -e "\n${GREEN}7. Vérification OCSP${NC}"
curl http://localhost:5004/check/99999999999999999999

# 8️⃣ Tests d'intégration
echo -e "\n${GREEN}8. Tests d'intégration${NC}"
python3 test_integration.py

# 9️⃣ Tests avancés
echo -e "\n${GREEN}9. Tests avancés (production-ready)${NC}"
python3 test_advanced.py

# 🔟 Ressources Docker
echo -e "\n${GREEN}10. Ressources système Docker${NC}"
docker stats --no-stream

# 1️⃣1️⃣ Swagger UI
echo -e "\n${GREEN}11. Swagger UI disponible sur http://localhost:8080${NC}"
echo "Pour démarrer: cd openapi && python3 -m http.server 8080"

echo -e "\n${BLUE}╔════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║         Démonstration terminée         ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════╝${NC}"
