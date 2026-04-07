"""
edge/offline_fallback.py
=========================
Mode dégradé quand le LLM est inaccessible (pas de réseau, API down).
L'agent bascule sur des règles simples mais efficaces.
La climatisation continue à fonctionner intelligemment sans LLM.
"""

import logging
from datetime import datetime
from agent.decision_engine import AgentDecision, ZoneDecision
from config.zones_config   import ZONES
from config.cabinet_schedule import get_current_period, PeriodType
from tools.temp_sensor     import read_temperatures
from tools.presence_detector import detect_presence
from config.thresholds     import TEMP_CONFORT_MAX, POWER_ECO_MAX

logger = logging.getLogger(__name__)


def run_fallback_rules() -> AgentDecision:
    """
    Règles simples mais robustes quand le LLM est indisponible.
    Basées sur : période du cabinet + température + présence.
    """
    periode    = get_current_period()
    type_p     = periode.get("type", PeriodType.FERME.value)
    temps      = read_temperatures().get("zones", [])
    presences  = detect_presence().get("zones", [])
    temp_map   = {z["zone_id"]: z.get("temperature_c", 25) for z in temps}
    pres_map   = {z["zone_id"]: z.get("personnes", 0)       for z in presences}

    decisions  = []
    for zid, zone in ZONES.items():
        temp    = temp_map.get(zid, 25.0)
        present = pres_map.get(zid, 0) > 0

        # Cabinet fermé → tout éteindre
        if type_p in (PeriodType.FERME.value, PeriodType.APRES_FERMETURE.value):
            decisions.append(ZoneDecision(zid, 0, "OFF", "[Fallback] Cabinet fermé"))
            continue

        # Pause déjeuner → ECO minimum
        if type_p == PeriodType.PAUSE_DEJEUNER.value:
            decisions.append(ZoneDecision(zid, 20, "ECO", "[Fallback] Pause déjeuner"))
            continue

        # Zone vide → ECO minimum
        if not present and type_p != PeriodType.AVANT_OUVERTURE.value:
            decisions.append(ZoneDecision(zid, 20, "ECO", "[Fallback] Zone vide"))
            continue

        # Pré-refroidissement → ECO modéré
        if type_p == PeriodType.AVANT_OUVERTURE.value and periode.get("pre_cool_actif"):
            decisions.append(ZoneDecision(zid, 40, "COOL", "[Fallback] Pré-refroidissement"))
            continue

        # Trop chaud → COOL proportionnel
        if temp > TEMP_CONFORT_MAX:
            puissance = min(POWER_ECO_MAX, int((temp - TEMP_CONFORT_MAX) * 15 + 30))
            decisions.append(ZoneDecision(zid, puissance, "COOL",
                                          f"[Fallback] Temp {temp}°C trop élevée"))
        else:
            decisions.append(ZoneDecision(zid, 20, "ECO", "[Fallback] Confort OK"))

    logger.warning(f"Fallback appliqué — {len(decisions)} zones gérées")
    return AgentDecision(
        decisions          = decisions,
        resume             = "Mode dégradé actif — LLM inaccessible",
        score_confort      = 0.6,
        economie_activee   = True,
        prochain_evenement = "Reconnexion LLM dès que possible",
        raw_text           = "",
        parsing_ok         = True,
    )
