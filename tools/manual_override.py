"""
tools/manual_override.py
=========================
Gestion du bouton de contrôle manuel.
Quand un employé presse le bouton, l'agent suspend ses décisions.
🔧 REMPLACER la simulation par la vraie lecture du bouton GPIO.
"""

import logging
from datetime import datetime, timedelta
from config.settings import SIMULATION_MODE

logger = logging.getLogger(__name__)

# État interne du override (persistant en mémoire pendant l'exécution)
_override_state = {
    "actif":     False,
    "depuis":    None,
    "duree_min": 30,     # durée par défaut en minutes
    "raison":    None,
}

TOOL_SCHEMA = {
    "name": "check_manual_override",
    "description": "Vérifie si un employé a activé le contrôle manuel et combien de temps il reste.",
    "input_schema": {"type": "object", "properties": {}, "required": []},
}


def check_manual_override() -> dict:
    """
    🔧 SIMULATION — REMPLACER par lecture bouton GPIO :
        import RPi.GPIO as GPIO
        pressed = GPIO.input(BUTTON_PIN) == GPIO.LOW
    """
    if _override_state["actif"] and _override_state["depuis"]:
        expire = _override_state["depuis"] + timedelta(minutes=_override_state["duree_min"])
        if datetime.now() > expire:
            _override_state["actif"] = False
            logger.info("Override manuel expiré — agent reprend le contrôle")

    return {
        "override_actif":   _override_state["actif"],
        "depuis":           _override_state["depuis"].isoformat() if _override_state["depuis"] else None,
        "duree_min":        _override_state["duree_min"],
        "reste_min":        _compute_reste(),
        "raison":           _override_state["raison"],
        "source":           "simulation",   # 🔧 → "gpio_bouton"
        "timestamp":        datetime.now().isoformat(),
    }


def set_override(actif: bool, duree_min: int = 30, raison: str = "Manuel"):
    """Appelé quand le bouton est pressé."""
    _override_state["actif"]     = actif
    _override_state["depuis"]    = datetime.now() if actif else None
    _override_state["duree_min"] = duree_min
    _override_state["raison"]    = raison
    logger.info(f"Override manuel : {'ACTIVÉ' if actif else 'DÉSACTIVÉ'} — {raison}")


def _compute_reste() -> int:
    if not _override_state["actif"] or not _override_state["depuis"]:
        return 0
    expire = _override_state["depuis"] + timedelta(minutes=_override_state["duree_min"])
    reste  = (expire - datetime.now()).total_seconds() / 60
    return max(0, int(reste))
