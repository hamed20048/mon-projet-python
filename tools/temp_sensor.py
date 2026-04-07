"""
tools/temp_sensor.py
=====================
Outil de lecture des capteurs de température et humidité.

MODE SIMULATION : génère des données réalistes selon l'heure et la saison.
🔧 REMPLACER le bloc SIMULATION par la vraie lecture GPIO/I2C.
"""

import random
import math
from datetime import datetime
from config.zones_config import ZONES, Zone
from config.settings import SIMULATION_MODE

# ── Schéma JSON exposé au LLM ───────────────────────────────────────────────
TOOL_SCHEMA = {
    "name": "read_temperatures",
    "description": (
        "Lit la température et l'humidité de toutes les zones du cabinet. "
        "Retourne les valeurs actuelles de chaque capteur."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "zone_id": {
                "type": "string",
                "description": "ID de la zone (optionnel). Si absent, lit toutes les zones.",
                "enum": list(ZONES.keys()) + ["all"],
            }
        },
        "required": [],
    },
}


def _simulate_temperature(zone: Zone) -> dict:
    """
    ════════════════════════════════════════════════════════════
    🔧 SIMULATION — À REMPLACER PAR LA VRAIE LECTURE CAPTEUR
    ════════════════════════════════════════════════════════════
    Remplacer par :
        import board, adafruit_dht
        dht = adafruit_dht.DHT22(board.D4)
        temp = dht.temperature
        humidity = dht.humidity

    Ou via MQTT :
        payload = mqtt_client.get_last(zone.capteur_temp_id)
        temp = payload["temperature"]
    ════════════════════════════════════════════════════════════
    """
    now   = datetime.now()
    heure = now.hour + now.minute / 60

    # Courbe journalière réaliste : fraîche la nuit, chaude l'après-midi
    base_ext   = 20 + 10 * math.sin(math.pi * (heure - 6) / 12)  # 20-30°C externe
    base_int   = base_ext - 3  # l'intérieur est légèrement plus frais par isolation

    # Effet présence : les gens dégagent de la chaleur
    presence_bonus = 0
    if 8 <= heure <= 12 or 14 <= heure <= 18:
        if zone.id == "salle_attente":
            presence_bonus = random.uniform(0.5, 2.5)   # salle d'attente se réchauffe vite
        else:
            presence_bonus = random.uniform(0.2, 1.0)

    temp     = round(base_int + presence_bonus + random.uniform(-0.3, 0.3), 1)
    humidity = round(40 + 20 * math.sin(math.pi * heure / 24) + random.uniform(-3, 3), 1)

    return {
        "zone_id":          zone.id,
        "zone_nom":         zone.nom,
        "temperature_c":    temp,
        "humidite_pct":     min(95, max(20, humidity)),
        "capteur_id":       zone.capteur_temp_id,
        "statut":           "ok",         # 🔧 REMPLACER : "ok" | "erreur" | "timeout"
        "timestamp":        now.isoformat(),
    }


def _read_real_temperature(zone: Zone) -> dict:
    """
    🔧 REMPLACER : lecture réelle depuis GPIO / MQTT / I2C
    Ce bloc est appelé quand SIMULATION_MODE = False
    """
    raise NotImplementedError(
        f"[{zone.id}] Lecture réelle non implémentée. "
        "Brancher le capteur et implémenter ici."
    )


def read_temperatures(zone_id: str = "all") -> dict:
    """Fonction principale appelée par l'agent via tool_registry."""
    zones_a_lire = (
        list(ZONES.values())
        if zone_id in ("all", "", None)
        else [ZONES[zone_id]] if zone_id in ZONES
        else []
    )

    if not zones_a_lire:
        return {"erreur": f"Zone inconnue : {zone_id}"}

    resultats = []
    for zone in zones_a_lire:
        try:
            if SIMULATION_MODE:
                data = _simulate_temperature(zone)
            else:
                data = _read_real_temperature(zone)   # 🔧 REMPLACER
            resultats.append(data)
        except Exception as e:
            resultats.append({
                "zone_id":    zone.id,
                "zone_nom":   zone.nom,
                "statut":     "erreur",
                "erreur":     str(e),
                "timestamp":  datetime.now().isoformat(),
            })

    return {
        "zones":      resultats,
        "nb_zones":   len(resultats),
        "timestamp":  datetime.now().isoformat(),
    }
