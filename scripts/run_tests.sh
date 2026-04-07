#!/usr/bin/env bash
# scripts/run_tests.sh
# ====================
# Lance tous les tests du projet avec rapport détaillé.
# Usage : bash scripts/run_tests.sh [options]
#   --unit         Tests unitaires uniquement (rapide)
#   --integration  Tests d'intégration uniquement
#   --all          Tous les tests (défaut)
#   --coverage     Avec rapport de couverture

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

# Couleurs
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}══════════════════════════════════════════${NC}"
echo -e "${BLUE}  CLIM-AI — Suite de tests${NC}"
echo -e "${BLUE}══════════════════════════════════════════${NC}"
echo ""

# Vérifier que pytest est installé
if ! python3 -m pytest --version &>/dev/null; then
    echo -e "${YELLOW}Installation de pytest...${NC}"
    pip install pytest pytest-cov --quiet
fi

# Forcer le mode simulation
export SIMULATION_MODE=true

# Arguments par défaut
PYTEST_ARGS="tests/ -v --tb=short"
MODE="all"

# Parser les arguments
for arg in "$@"; do
    case $arg in
        --unit)
            PYTEST_ARGS="tests/test_config.py tests/test_tools.py tests/test_agent.py -v --tb=short"
            MODE="unit"
            ;;
        --integration)
            PYTEST_ARGS="tests/test_integration.py -v --tb=short"
            MODE="integration"
            ;;
        --coverage)
            PYTEST_ARGS="tests/ -v --tb=short --cov=. --cov-report=html --cov-report=term-missing"
            ;;
        --all)
            MODE="all"
            ;;
    esac
done

echo -e "Mode     : ${YELLOW}${MODE}${NC}"
echo -e "Commande : python3 -m pytest ${PYTEST_ARGS}"
echo ""

# Lancer les tests
if python3 -m pytest $PYTEST_ARGS; then
    echo ""
    echo -e "${GREEN}✅ Tous les tests passent !${NC}"
    exit 0
else
    echo ""
    echo -e "${RED}❌ Des tests ont échoué.${NC}"
    exit 1
fi
