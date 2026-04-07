"""
config/settings.py
==================
Configuration globale de l'agent de climatisation intelligente.
Toutes les constantes et paramètres centralisés ici.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────
# CHEMINS
# ─────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# ─────────────────────────────────────────────
# LLM
# ─────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LLM_MODEL         = "claude-opus-4-5"
LLM_MAX_TOKENS    = 1500
LLM_TEMPERATURE   = 0          # 0 = déterministe → meilleures décisions techniques

# ─────────────────────────────────────────────
# BOUCLE AGENTIQUE
# ─────────────────────────────────────────────
LOOP_INTERVAL_SECONDS = 60     # fréquence de décision : toutes les 60 s
MAX_ITERATIONS        = 8      # max appels LLM par cycle (stop_guard)
MAX_LOOP_SECONDS      = 45     # timeout d'un cycle complet

# ─────────────────────────────────────────────
# MÉTÉO EXTERNE
# ─────────────────────────────────────────────
# 🔧 REMPLACER : mettre les coordonnées GPS réelles du cabinet
CABINET_LATITUDE  = 36.8065
CABINET_LONGITUDE = 10.1815
WEATHER_API_URL   = "https://api.open-meteo.com/v1/forecast"

# ─────────────────────────────────────────────
# BASE DE DONNÉES LOCALE (SQLite sur Edge)
# ─────────────────────────────────────────────
DB_PATH = DATA_DIR / "agent_memory.db"

# ─────────────────────────────────────────────
# DASHBOARD API
# ─────────────────────────────────────────────
API_HOST = "0.0.0.0"
API_PORT = 8000

# ─────────────────────────────────────────────
# MODE
# ─────────────────────────────────────────────
SIMULATION_MODE = True   # True = données simulées | False = vrais capteurs
DEBUG_MODE      = True   # logs détaillés
