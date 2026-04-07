"""
memory/consumption_history.py
==============================
Historique détaillé de consommation électrique.
Calcule les économies réalisées par rapport à un système classique,
génère les tendances et détecte les anomalies de consommation.
"""

import logging
from datetime import datetime, timedelta
from memory.long_term import LongTermMemory
from config.energy_tariffs import PUISSANCE_CLIM_KW, TARIFS

logger = logging.getLogger(__name__)

# Hypothèse système classique : tourne à 100% pendant toutes les heures d'ouverture
HEURES_OUVERTURE_PAR_JOUR = 9.0    # 8h → 17h en moyenne
COUT_SYSTEME_CLASSIQUE_PAR_JOUR = (
    PUISSANCE_CLIM_KW * HEURES_OUVERTURE_PAR_JOUR
    * TARIFS["heure_normale"].prix_kwh_tnd
)


class ConsumptionHistory:
    def __init__(self, db: LongTermMemory):
        self._db = db

    def get_rapport_journalier(self) -> dict:
        """Rapport complet de la journée en cours."""
        stats    = self._db.get_stats_journalieres(jours=1)
        conso_h  = self._db.get_consommation_par_heure(jours=1)

        cout_agent    = stats.get("cout_total", 0.0) or 0.0
        cout_classique = COUT_SYSTEME_CLASSIQUE_PAR_JOUR

        economie_tnd = max(0.0, cout_classique - cout_agent)
        economie_pct = (economie_tnd / cout_classique * 100) if cout_classique > 0 else 0.0

        return {
            "date":              datetime.now().strftime("%d/%m/%Y"),
            "cout_agent_tnd":    round(cout_agent, 3),
            "cout_classique_tnd": round(cout_classique, 3),
            "economie_tnd":      round(economie_tnd, 3),
            "economie_pct":      round(economie_pct, 1),
            "score_confort_moy": round(stats.get("confort_moy", 0.0) or 0.0, 2),
            "nb_decisions":      stats.get("nb_decisions", 0),
            "consommation_par_heure": conso_h,
        }

    def get_rapport_mensuel(self) -> dict:
        """Rapport du mois en cours."""
        stats = self._db.get_stats_journalieres(jours=30)
        cout_agent     = stats.get("cout_total", 0.0) or 0.0
        cout_classique = COUT_SYSTEME_CLASSIQUE_PAR_JOUR * 30
        economie       = max(0.0, cout_classique - cout_agent)

        return {
            "periode":            "30 derniers jours",
            "cout_agent_tnd":     round(cout_agent, 2),
            "cout_classique_tnd": round(cout_classique, 2),
            "economie_tnd":       round(economie, 2),
            "economie_pct":       round(economie / cout_classique * 100, 1) if cout_classique else 0,
            "score_confort_moy":  round(stats.get("confort_moy", 0.0) or 0.0, 2),
        }

    def detect_anomalies(self) -> list[dict]:
        """Détecte les consommations anormales (pic ou absence)."""
        anomalies = []
        conso_h   = self._db.get_consommation_par_heure(jours=7)

        if not conso_h:
            return anomalies

        moy_globale = sum(h["conso_moy"] for h in conso_h) / len(conso_h)

        for heure_data in conso_h:
            conso = heure_data.get("conso_moy", 0)
            heure = heure_data.get("heure", "?")

            if conso > moy_globale * 2.0:
                anomalies.append({
                    "type":    "pic_consommation",
                    "heure":   heure,
                    "valeur":  round(conso, 3),
                    "message": f"Consommation {conso:.2f}kW à {heure}h (moyenne {moy_globale:.2f}kW)",
                })

        return anomalies

    def get_summary_for_prompt(self) -> str:
        """Résumé court pour injection dans le prompt LLM."""
        rapport = self.get_rapport_journalier()
        return (
            f"Aujourd'hui : coût agent={rapport['cout_agent_tnd']}TND "
            f"vs classique={rapport['cout_classique_tnd']}TND "
            f"→ économie={rapport['economie_pct']}%"
        )
