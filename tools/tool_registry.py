"""
tools/tool_registry.py
=======================
Registre central de tous les outils disponibles pour l'agent.
Associe chaque nom d'outil à sa fonction Python et son schéma JSON.
L'agent LLM voit les schémas → choisit → le registry exécute.
"""

import logging
from tools.temp_sensor       import read_temperatures, TOOL_SCHEMA as S_TEMP
from tools.presence_detector import detect_presence,   TOOL_SCHEMA as S_PRES
from tools.clim_controller   import control_clim,      TOOL_SCHEMA as S_CLIM
from tools.weather_fetcher   import get_weather,        TOOL_SCHEMA as S_WEATHER
from tools.energy_monitor    import get_energy,         TOOL_SCHEMA as S_ENERGY
from tools.schedule_checker  import check_schedule,     TOOL_SCHEMA as S_SCHED
from tools.manual_override   import check_manual_override, TOOL_SCHEMA as S_MANUAL
from tools.alert_system      import check_alerts,       TOOL_SCHEMA as S_ALERT

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# SCHÉMAS exposés au LLM
# ─────────────────────────────────────────────
ALL_TOOL_SCHEMAS = [
    S_TEMP, S_PRES, S_CLIM, S_WEATHER,
    S_ENERGY, S_SCHED, S_MANUAL, S_ALERT,
]

# ─────────────────────────────────────────────
# MAP nom → fonction Python
# ─────────────────────────────────────────────
TOOL_MAP: dict = {
    "read_temperatures":    read_temperatures,
    "detect_presence":      detect_presence,
    "control_clim":         control_clim,
    "get_weather":          get_weather,
    "get_energy":           get_energy,
    "check_schedule":       check_schedule,
    "check_manual_override": check_manual_override,
    "check_alerts":         check_alerts,
}


def execute_tool(tool_name: str, tool_input: dict) -> str:
    """
    Exécute un outil par son nom avec ses paramètres.
    Retourne une chaîne JSON-serializable pour l'injecter dans l'historique LLM.
    """
    import json

    if tool_name not in TOOL_MAP:
        msg = f"Outil inconnu : '{tool_name}'. Disponibles : {list(TOOL_MAP.keys())}"
        logger.error(msg)
        return json.dumps({"erreur": msg})

    try:
        fn     = TOOL_MAP[tool_name]
        result = fn(**tool_input) if tool_input else fn()
        logger.debug(f"Outil '{tool_name}' exécuté OK")
        return json.dumps(result, ensure_ascii=False, default=str)
    except Exception as e:
        logger.exception(f"Erreur outil '{tool_name}' : {e}")
        return json.dumps({"erreur": str(e), "outil": tool_name})
