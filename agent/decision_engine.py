"""
agent/decision_engine.py
=========================
Parse et valide la décision finale du LLM.
Transforme le bloc FINAL_DECISION en commandes exécutables.
"""

import json
import re
import logging
from dataclasses import dataclass
from typing import Optional
from config.thresholds import POWER_MIN_PCT, POWER_MAX_PCT, POWER_ECO_MAX

logger = logging.getLogger(__name__)


@dataclass
class ZoneDecision:
    zone_id:        str
    puissance_pct:  int
    mode:           str   # COOL | OFF | ECO
    justification:  str


@dataclass
class AgentDecision:
    decisions:         list[ZoneDecision]
    resume:            str
    score_confort:     float
    economie_activee:  bool
    prochain_evenement: str
    raw_text:          str
    parsing_ok:        bool


def parse_llm_decision(llm_text: str) -> AgentDecision:
    """
    Extrait et valide le bloc FINAL_DECISION du texte LLM.
    Robuste aux variations de formatage.
    """
    # Chercher le bloc JSON après FINAL_DECISION:
    pattern = r"FINAL_DECISION:\s*(\{.*\})"
    match   = re.search(pattern, llm_text, re.DOTALL)

    if not match:
        logger.warning("FINAL_DECISION non trouvé dans la réponse LLM")
        return _fallback_decision("Parsing échoué — aucun FINAL_DECISION trouvé", llm_text)

    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError as e:
        logger.warning(f"JSON invalide dans FINAL_DECISION : {e}")
        return _fallback_decision(f"JSON invalide : {e}", llm_text)

    # Parser chaque décision de zone
    zone_decisions = []
    for zd in data.get("decisions", []):
        puissance = _clamp_power(
            int(zd.get("puissance_pct", 0)),
            zd.get("mode", "OFF")
        )
        zone_decisions.append(ZoneDecision(
            zone_id       = zd.get("zone_id", "inconnu"),
            puissance_pct = puissance,
            mode          = zd.get("mode", "OFF").upper(),
            justification = zd.get("justification", ""),
        ))

    if not zone_decisions:
        return _fallback_decision("Aucune décision de zone dans FINAL_DECISION", llm_text)

    return AgentDecision(
        decisions          = zone_decisions,
        resume             = data.get("resume", ""),
        score_confort      = float(data.get("score_confort", 0.5)),
        economie_activee   = bool(data.get("economie_activee", False)),
        prochain_evenement = data.get("prochain_evenement", ""),
        raw_text           = llm_text,
        parsing_ok         = True,
    )


def _clamp_power(puissance: int, mode: str) -> int:
    """Valide et contraint la puissance dans les limites autorisées."""
    if mode == "OFF":
        return 0
    if mode == "ECO":
        puissance = min(puissance, POWER_ECO_MAX)
    puissance = max(POWER_MIN_PCT if puissance > 0 else 0,
                    min(POWER_MAX_PCT, puissance))
    return puissance


def _fallback_decision(raison: str, raw: str) -> AgentDecision:
    """Décision de secours si le parsing échoue : tout en mode ECO 30%."""
    from config.zones_config import ZONES
    logger.error(f"Fallback décision activé : {raison}")
    return AgentDecision(
        decisions=[
            ZoneDecision(z, 30, "ECO", f"Fallback sécurité : {raison}")
            for z in ZONES
        ],
        resume             = f"Fallback activé : {raison}",
        score_confort      = 0.3,
        economie_activee   = True,
        prochain_evenement = "Vérifier la réponse LLM",
        raw_text           = raw,
        parsing_ok         = False,
    )
