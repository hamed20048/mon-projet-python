#!/usr/bin/env bash
# scripts/setup.sh
# ================
# Installation automatique du projet sur PC (simulation) ou Raspberry Pi (edge).
# Usage : bash scripts/setup.sh [--mode=simulation|edge]

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; RED='\033[0;31m'; NC='\033[0m'

MODE="simulation"
for arg in "$@"; do
    case $arg in --mode=*) MODE="${arg#*=}" ;; esac
done

echo -e "${BLUE}══════════════════════════════════════════${NC}"
echo -e "${BLUE}  CLIM-AI — Installation (${MODE})${NC}"
echo -e "${BLUE}══════════════════════════════════════════${NC}"
echo ""

# 1. Vérifier Python
echo -e "${YELLOW}1. Vérification Python...${NC}"
python3 --version || { echo -e "${RED}Python 3 requis${NC}"; exit 1; }
PYVER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo -e "   Python ${PYVER} — OK"

# 2. Environnement virtuel
echo -e "${YELLOW}2. Création de l'environnement virtuel...${NC}"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "   venv/ créé"
else
    echo "   venv/ déjà existant"
fi

# 3. Activer et installer
echo -e "${YELLOW}3. Installation des dépendances...${NC}"
source venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo "   Dépendances de base installées"

# 4. Dépendances Edge (Raspberry Pi)
if [ "$MODE" == "edge" ]; then
    echo -e "${YELLOW}4. Installation dépendances Edge (Raspberry Pi)...${NC}"
    pip install RPi.GPIO adafruit-circuitpython-dht paho-mqtt spidev -q 2>/dev/null || \
        echo -e "   ${YELLOW}⚠ Certains packages Edge non disponibles sur cette plateforme${NC}"
fi

# 5. Configuration .env
echo -e "${YELLOW}5. Configuration .env...${NC}"
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "   .env créé depuis .env.example"
    echo -e "   ${RED}⚠ IMPORTANT : Éditez .env et ajoutez votre ANTHROPIC_API_KEY${NC}"
else
    echo "   .env existe déjà"
fi

# 6. Répertoires
echo -e "${YELLOW}6. Création des répertoires...${NC}"
mkdir -p data logs
echo "   data/ et logs/ créés"

# 7. Tests de vérification
echo -e "${YELLOW}7. Vérification rapide des imports...${NC}"
python3 -c "
import sys; sys.path.insert(0,'.')
import config.settings as s
s.SIMULATION_MODE = True
from tools.tool_registry import ALL_TOOL_SCHEMAS, TOOL_MAP
from agent.decision_engine import parse_llm_decision
from edge.offline_fallback import run_fallback_rules
print('   Imports critiques OK')
"

echo ""
echo -e "${GREEN}══════════════════════════════════════════${NC}"
echo -e "${GREEN}  ✅ Installation terminée !${NC}"
echo -e "${GREEN}══════════════════════════════════════════${NC}"
echo ""
echo -e "Prochaines étapes :"
echo -e "  1. Éditer ${YELLOW}.env${NC} et ajouter ANTHROPIC_API_KEY"
echo -e "  2. Activer l'env virtuel : ${YELLOW}source venv/bin/activate${NC}"
echo -e "  3. Lancer l'agent       : ${YELLOW}python main.py${NC}"
echo -e "  4. Ouvrir le dashboard  : ${YELLOW}http://localhost:8000${NC}"
echo ""
