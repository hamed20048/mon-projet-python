"""
tools/clim_controller.py
=========================
Commande physique des unités de climatisation.
Contrôle la puissance (0-100%) et le mode (COOL/OFF/ECO) de chaque zone.

🔧 REMPLACER le bloc SIMULATION par l'envoi réel des commandes
   (IR blaster, relais GPIO, protocole MQTT, API constructeur).
"""

import logging
from datetime import datetime
from typing import Literal
from config.zones_config import ZONES
from config.settings import SIMULATION_MODE

logger = logging.getLogger(__name__)

ModeType = Literal["COOL", "OFF", "ECO"]

# État simulé de chaque unité (dict mutable = persistant en mémoire)
_etat_clim: dict[str, dict] = {
    zid: {"puissance_pct": 0, "mode": "OFF", "actif": False}
    for zid in ZONES
}

TOOL_SCHEMA = {
    "name": "control_clim",
    "description": (
        "Envoie une commande à la climatisation d'une ou toutes les zones. "
        "Définit la puissance (0-100%) et le mode de fonctionnement."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "zone_id": {
                "type": "string",
                "description": "Zone à contrôler, ou 'all' pour toutes.",
                "enum": list(ZONES.keys()) + ["all"],
            },
            "puissance_pct": {
                "type": "integer",
                "description": "Puissance de 0 à 100%. 0 = arrêt.",
                "minimum": 0, "maximum": 100,
            },
            "mode": {
                "type": "string",
                "description": "COOL=refroidissement normal | OFF=arrêt | ECO=économie (puissance limitée à 60%)",
                "enum": ["COOL", "OFF", "ECO"],
            },
        },
        "required": ["zone_id", "puissance_pct", "mode"],
    },
}


def _send_command_simulation(zone_id: str, puissance: int, mode: str) -> bool:
    """
    ════════════════════════════════════════════════════════════
    🔧 SIMULATION — À REMPLACER PAR LA VRAIE COMMANDE
    ════════════════════════════════════════════════════════════
    Remplacer par l'une des options :

    Option 1 — GPIO/Relais :
        import RPi.GPIO as GPIO
        GPIO.output(zone.clim_unit_id, GPIO.HIGH if puissance > 0 else GPIO.LOW)

    Option 2 — IR Blaster (lirc) :
        import subprocess
        cmd = f"irsend SEND_ONCE CLIM_{zone_id} POWER_{puissance}"
        subprocess.run(cmd, shell=True)

    Option 3 — MQTT :
        mqtt_client.publish(
            f"clim/{zone_id}/command",
            json.dumps({"power": puissance, "mode": mode})
        )

    Option 4 — API constructeur (Daikin, Mitsubishi, etc.) :
        requests.post(zone.api_url, json={"power": puissance, "mode": mode})
    ════════════════════════════════════════════════════════════
    """
    _etat_clim[zone_id] = {
        "puissance_pct": puissance,
        "mode":          mode,
        "actif":         puissance > 0,
        "timestamp":     datetime.now().isoformat(),
    }
    logger.info(f"[SIMULATION] Clim {zone_id} → {mode} {puissance}%")
    return True


def control_clim(zone_id: str, puissance_pct: int, mode: ModeType) -> dict:
    """Fonction principale appelée par l'agent."""
    # Validation sécurité
    puissance_pct = max(0, min(100, puissance_pct))
    if mode == "ECO":
        puissance_pct = min(puissance_pct, 60)   # cap ECO à 60%
    if mode == "OFF":
        puissance_pct = 0

    zones_a_piloter = (
        list(ZONES.keys()) if zone_id == "all" else [zone_id]
    )

    resultats = []
    for zid in zones_a_piloter:
        if zid not in ZONES:
            resultats.append({"zone_id": zid, "statut": "erreur", "msg": "Zone inconnue"})
            continue
        try:
            ok = (
                _send_command_simulation(zid, puissance_pct, mode)
                if SIMULATION_MODE
                else _send_command_real(zid, puissance_pct, mode)   # 🔧 REMPLACER
            )
            resultats.append({
                "zone_id":      zid,
                "zone_nom":     ZONES[zid].nom,
                "puissance_pct": puissance_pct,
                "mode":          mode,
                "statut":        "ok" if ok else "erreur",
                "timestamp":     datetime.now().isoformat(),
            })
        except Exception as e:
            resultats.append({"zone_id": zid, "statut": "erreur", "msg": str(e)})

    return {"commandes": resultats, "timestamp": datetime.now().isoformat()}


def get_clim_state() -> dict:
    """Retourne l'état actuel de toutes les unités de climatisation."""
    return {"etats": _etat_clim, "timestamp": datetime.now().isoformat()}


def _send_command_real(zone_id: str, puissance: int, mode: str) -> bool:
    """🔧 REMPLACER : implémentation réelle de la commande."""
    raise NotImplementedError("Commande réelle non implémentée")
