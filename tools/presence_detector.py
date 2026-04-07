"""
tools/presence_detector.py
===========================
Détection de présence dans chaque zone du cabinet.
Retourne le nombre estimé de personnes et l'état d'occupation.

MODE SIMULATION : simule des patterns réalistes d'affluence patients.
🔧 REMPLACER par vraie lecture capteur PIR / badge RFID / caméra.
"""

import random
import math
from datetime import datetime
from config.zones_config import ZONES
from config.cabinet_schedule import get_current_period, PeriodType
from config.settings import SIMULATION_MODE

TOOL_SCHEMA = {
    "name": "detect_presence",
    "description": (
        "Détecte la présence et estime le nombre de personnes dans chaque zone. "
        "Essentiel pour adapter la puissance de climatisation à l'occupation réelle."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "zone_id": {
                "type": "string",
                "description": "ID de la zone ou 'all' pour toutes.",
                "enum": list(ZONES.keys()) + ["all"],
            }
        },
        "required": [],
    },
}


def _simulate_presence(zone_id: str) -> dict:
    """
    ════════════════════════════════════════════════════════════
    🔧 SIMULATION — À REMPLACER PAR LA VRAIE DÉTECTION
    ════════════════════════════════════════════════════════════
    Remplacer par :
        # Capteur PIR via GPIO :
        import RPi.GPIO as GPIO
        presence = GPIO.input(zone.capteur_pres_id) == GPIO.HIGH

        # Ou comptage via MQTT :
        count = mqtt_client.get_last(zone.capteur_pres_id)["count"]

        # Ou badge RFID / caméra :
        count = camera_api.count_people(zone_id)
    ════════════════════════════════════════════════════════════
    """
    now      = datetime.now()
    heure    = now.hour + now.minute / 60
    periode  = get_current_period()

    if periode["type"] in (PeriodType.FERME.value, PeriodType.APRES_FERMETURE.value):
        return {"zone_id": zone_id, "personnes": 0, "occupe": False, "confidence": 1.0}

    if periode["type"] == PeriodType.PAUSE_DEJEUNER.value:
        return {"zone_id": zone_id, "personnes": 0, "occupe": False, "confidence": 0.9}

    if periode["type"] == PeriodType.AVANT_OUVERTURE.value:
        # Peut-être 1-2 employés qui arrivent tôt
        n = random.choices([0, 1, 2], weights=[60, 30, 10])[0]
        return {"zone_id": zone_id, "personnes": n, "occupe": n > 0, "confidence": 0.7}

    # Cabinet ouvert — simule l'affluence selon la zone et l'heure
    if zone_id == "salle_attente":
        # Pic matin 9h-11h et après-midi 15h-17h
        pic_matin   = math.exp(-((heure - 9.5) ** 2) / 1.5)
        pic_apm     = math.exp(-((heure - 16.0) ** 2) / 1.5)
        affluence   = max(pic_matin, pic_apm)
        max_patients = 6
        n = int(affluence * max_patients * random.uniform(0.5, 1.2))
        n = max(0, min(8, n))
    elif zone_id == "consultation_1":
        # Occupée la plupart du temps quand ouvert
        n = random.choices([0, 1, 2], weights=[15, 75, 10])[0]
    elif zone_id == "bureau":
        # Toujours 1 secrétaire pendant les heures d'ouverture
        n = random.choices([0, 1, 2], weights=[5, 85, 10])[0]
    else:
        n = random.choices([0, 1], weights=[50, 50])[0]

    return {
        "zone_id":    zone_id,
        "personnes":  n,
        "occupe":     n > 0,
        "confidence": 0.85,   # 🔧 REMPLACER : confidence réelle du capteur
        "timestamp":  now.isoformat(),
    }


def detect_presence(zone_id: str = "all") -> dict:
    """Fonction principale appelée par l'agent."""
    zones_ids = list(ZONES.keys()) if zone_id in ("all", "", None) else [zone_id]
    resultats = []

    for zid in zones_ids:
        try:
            if SIMULATION_MODE:
                data = _simulate_presence(zid)
            else:
                # 🔧 REMPLACER : appel réel capteur
                raise NotImplementedError("Capteur PIR non branché")
            data["zone_nom"] = ZONES[zid].nom if zid in ZONES else zid
            resultats.append(data)
        except Exception as e:
            resultats.append({"zone_id": zid, "erreur": str(e), "statut": "erreur"})

    total_personnes = sum(r.get("personnes", 0) for r in resultats)
    return {
        "zones":             resultats,
        "total_personnes":   total_personnes,
        "au_moins_un_zone_occupe": any(r.get("occupe", False) for r in resultats),
        "timestamp":         datetime.now().isoformat(),
    }
