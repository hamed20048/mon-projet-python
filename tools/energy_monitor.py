"""
tools/energy_monitor.py
========================
Mesure et calcul de la consommation électrique en temps réel.
🔧 REMPLACER la simulation par un vrai capteur de courant (ex: ACS712).
"""

import random
from datetime import datetime
from config.energy_tariffs import get_tarif_actuel, PUISSANCE_CLIM_KW, calcul_cout_horaire
from tools.clim_controller import get_clim_state

TOOL_SCHEMA = {
    "name": "get_energy",
    "description": "Retourne la consommation électrique actuelle et le coût estimé.",
    "input_schema": {"type": "object", "properties": {}, "required": []},
}


def get_energy() -> dict:
    """
    🔧 SIMULATION — REMPLACER par lecture capteur de courant réel.
    Ex: ACS712 via ADC (MCP3008) sur GPIO SPI.
    """
    etat   = get_clim_state()["etats"]
    tarif  = get_tarif_actuel()
    total_pct = sum(z.get("puissance_pct", 0) for z in etat.values())
    nb_zones  = max(1, len(etat))
    pct_moy   = total_pct / nb_zones

    kw_reel     = PUISSANCE_CLIM_KW * (pct_moy / 100) * nb_zones
    cout_heure  = round(kw_reel * tarif["prix"], 3)

    return {
        "consommation_kw":    round(kw_reel, 2),
        "cout_heure_tnd":     cout_heure,
        "tarif_actuel":       tarif,
        "puissance_moy_pct":  round(pct_moy, 1),
        "nb_zones_actives":   sum(1 for z in etat.values() if z.get("actif")),
        "source":             "simulation",   # 🔧 → "capteur_ACS712"
        "timestamp":          datetime.now().isoformat(),
    }
