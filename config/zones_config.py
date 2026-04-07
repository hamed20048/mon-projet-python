"""
config/zones_config.py
=======================
Définition des zones physiques du cabinet.
🔧 REMPLACER : noms et nombre de zones selon le plan réel du cabinet
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Zone:
    id:                 str
    nom:                str
    surface_m2:         float
    priorite:           int           # 1 = plus haute priorité
    temp_cible:         float         # température de confort (°C)
    temp_cible_vide:    float         # temp quand personne (économie)
    # 🔧 REMPLACER : pin GPIO ou adresse MQTT du capteur de température
    capteur_temp_id:    str = "simulated"
    # 🔧 REMPLACER : pin GPIO ou adresse MQTT du capteur de présence
    capteur_pres_id:    str = "simulated"
    # 🔧 REMPLACER : id de l'unité de climatisation (IR, MQTT, relais)
    clim_unit_id:       str = "simulated"


# 🔧 REMPLACER : zones réelles du cabinet
ZONES: dict[str, Zone] = {
    "salle_attente": Zone(
        id="salle_attente",
        nom="Salle d'attente",
        surface_m2=20.0,
        priorite=1,          # priorité max : patients présents
        temp_cible=24.0,
        temp_cible_vide=28.0,
        capteur_temp_id="DHT22_PIN4",      # 🔧 REMPLACER
        capteur_pres_id="PIR_PIN17",       # 🔧 REMPLACER
        clim_unit_id="CLIM_IR_ZONE1",     # 🔧 REMPLACER
    ),
    "consultation_1": Zone(
        id="consultation_1",
        nom="Salle de consultation 1",
        surface_m2=12.0,
        priorite=1,
        temp_cible=23.5,
        temp_cible_vide=28.0,
        capteur_temp_id="DHT22_PIN5",      # 🔧 REMPLACER
        capteur_pres_id="PIR_PIN27",       # 🔧 REMPLACER
        clim_unit_id="CLIM_IR_ZONE2",     # 🔧 REMPLACER
    ),
    "bureau": Zone(
        id="bureau",
        nom="Bureau secrétariat",
        surface_m2=10.0,
        priorite=2,
        temp_cible=25.0,
        temp_cible_vide=28.0,
        capteur_temp_id="DHT22_PIN6",      # 🔧 REMPLACER
        capteur_pres_id="PIR_PIN22",       # 🔧 REMPLACER
        clim_unit_id="CLIM_IR_ZONE3",     # 🔧 REMPLACER
    ),
}

ZONES_LIST = list(ZONES.values())
