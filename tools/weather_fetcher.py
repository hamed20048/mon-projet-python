"""
tools/weather_fetcher.py
=========================
Récupère les données météo extérieures.
Utilise Open-Meteo (API gratuite, pas de clé nécessaire).
🔧 REMPLACER les coordonnées GPS par celles du cabinet.
"""

import math
import random
from datetime import datetime
from config.settings import SIMULATION_MODE, CABINET_LATITUDE, CABINET_LONGITUDE

TOOL_SCHEMA = {
    "name": "get_weather",
    "description": "Récupère la température extérieure et les conditions météo actuelles.",
    "input_schema": {"type": "object", "properties": {}, "required": []},
}


def _simulate_weather() -> dict:
    """
    🔧 SIMULATION — À REMPLACER par appel réel API ou capteur extérieur.
    Vraie API : requests.get(WEATHER_API_URL, params={lat, lon, ...})
    """
    heure = datetime.now().hour + datetime.now().minute / 60
    temp_ext = round(18 + 14 * math.sin(math.pi * (heure - 6) / 14) + random.uniform(-1, 1), 1)
    return {
        "temperature_ext_c": temp_ext,
        "humidite_pct":      round(45 + random.uniform(-10, 10), 1),
        "ensoleillement":    "fort" if 10 <= heure <= 16 else "faible",
        "vent_kmh":          round(random.uniform(5, 25), 1),
        "source":            "simulation",   # 🔧 REMPLACER par "open-meteo"
        "timestamp":         datetime.now().isoformat(),
    }


def get_weather() -> dict:
    if SIMULATION_MODE:
        return _simulate_weather()
    try:
        import requests   # 🔧 REMPLACER : vraie implémentation
        params = {
            "latitude": CABINET_LATITUDE, "longitude": CABINET_LONGITUDE,
            "current": ["temperature_2m", "relative_humidity_2m", "wind_speed_10m"],
            "wind_speed_unit": "kmh",
        }
        r = requests.get("https://api.open-meteo.com/v1/forecast", params=params, timeout=5)
        data = r.json()["current"]
        return {
            "temperature_ext_c": data["temperature_2m"],
            "humidite_pct":      data["relative_humidity_2m"],
            "vent_kmh":          data["wind_speed_10m"],
            "source":            "open-meteo",
            "timestamp":         datetime.now().isoformat(),
        }
    except Exception as e:
        return {"erreur": str(e), "source": "api", "timestamp": datetime.now().isoformat()}
