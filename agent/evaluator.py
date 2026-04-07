"""
agent/evaluator.py
==================
Évalue la qualité de chaque décision après exécution.
Calcule un score de confort et d'économie pour alimenter l'apprentissage.
"""

import logging
from datetime import datetime
from agent.decision_engine import AgentDecision
from config.thresholds import TEMP_CONFORT_MIN, TEMP_CONFORT_MAX
from config.zones_config import ZONES

logger = logging.getLogger(__name__)


class Evaluator:
    def evaluate(
        self,
        decision:      AgentDecision,
        temperatures:  list[dict],
        presence_data: list[dict],
        energy_data:   dict,
    ) -> dict:
        """
        Évalue la décision prise et retourne un rapport de qualité.
        Ce rapport est stocké en mémoire long terme pour l'apprentissage.
        """
        scores = []

        for zone_data in temperatures:
            zid  = zone_data.get("zone_id")
            temp = zone_data.get("temperature_c", 25.0)
            zone = ZONES.get(zid)
            if not zone:
                continue

            # Score de confort : 1.0 si dans la plage, 0 si hors plage
            score = self._score_confort(temp, zone.temp_cible)
            scores.append(score)

        confort_moy = sum(scores) / len(scores) if scores else 0.5

        # Évaluation énergétique
        tarif_cle     = energy_data.get("tarif_actuel", {}).get("cle", "heure_normale")
        eco_score     = 1.0 if tarif_cle == "heure_creuse" and decision.economie_activee else 0.7
        cout_heure    = energy_data.get("cout_heure_tnd", 0.0)

        rapport = {
            "score_confort":    round(confort_moy, 3),
            "score_economie":   round(eco_score, 3),
            "score_global":     round((confort_moy * 0.7 + eco_score * 0.3), 3),
            "cout_heure_tnd":   cout_heure,
            "parsing_ok":       decision.parsing_ok,
            "zones_evaluees":   len(scores),
            "timestamp":        datetime.now().isoformat(),
        }

        niveau = "✅ EXCELLENT" if rapport["score_global"] > 0.8 else \
                 "🟡 ACCEPTABLE" if rapport["score_global"] > 0.6 else "🔴 MAUVAIS"
        logger.info(f"Évaluation : {niveau} — confort={confort_moy:.2f} éco={eco_score:.2f}")

        return rapport

    @staticmethod
    def _score_confort(temp: float, temp_cible: float) -> float:
        """Score 0→1 basé sur l'écart à la température cible."""
        ecart = abs(temp - temp_cible)
        if ecart <= 0.5:
            return 1.0
        if ecart <= 1.5:
            return 0.8
        if ecart <= 3.0:
            return 0.5
        return max(0.0, 1.0 - ecart / 10)
