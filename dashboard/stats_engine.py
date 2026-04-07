"""
dashboard/stats_engine.py
==========================
Calcule toutes les statistiques affichées dans le dashboard :
économies réalisées, score de confort, graphiques de consommation.
"""

import logging
from datetime import datetime
from memory.long_term import LongTermMemory
from memory.consumption_history import ConsumptionHistory

logger = logging.getLogger(__name__)


class StatsEngine:
    def __init__(self, db: LongTermMemory):
        self._db      = db
        self._history = ConsumptionHistory(db)

    def get_full_stats(self) -> dict:
        """Toutes les stats pour le dashboard principal."""
        journalier = self._history.get_rapport_journalier()
        mensuel    = self._history.get_rapport_mensuel()
        anomalies  = self._history.detect_anomalies()
        conso_h    = self._db.get_consommation_par_heure(jours=7)
        stats_7j   = self._db.get_stats_journalieres(jours=7)

        return {
            "journalier":          journalier,
            "mensuel":             mensuel,
            "anomalies":           anomalies,
            "consommation_hebdo":  conso_h,
            "stats_7_jours":       stats_7j,
            "timestamp":           datetime.now().isoformat(),
        }

    def get_kpi_summary(self) -> dict:
        """KPIs principaux : 4 chiffres clés pour le haut du dashboard."""
        rapp  = self._history.get_rapport_journalier()
        stats = self._db.get_stats_journalieres(jours=1)
        return {
            "economie_pct_aujourd_hui":   rapp.get("economie_pct", 0),
            "cout_aujourd_hui_tnd":       rapp.get("cout_agent_tnd", 0),
            "score_confort_moy":          round(stats.get("confort_moy", 0) or 0, 2),
            "nb_decisions_aujourd_hui":   stats.get("nb_decisions", 0),
        }
