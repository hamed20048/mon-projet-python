"""
memory/pattern_learner.py
==========================
Apprentissage des patterns d'occupation et de température du cabinet.
L'agent s'améliore automatiquement chaque semaine grâce à l'historique.
Plus il tourne, plus ses décisions sont précises.
"""

import logging
from datetime import datetime
from memory.long_term import LongTermMemory
from config.thresholds import MIN_SAMPLES_LEARNING

logger = logging.getLogger(__name__)


class PatternLearner:
    def __init__(self, db: LongTermMemory):
        self._db = db

    def learn_from_history(self) -> dict:
        """
        Analyse l'historique et met à jour les patterns heure par heure.
        À appeler périodiquement (ex: chaque nuit à minuit ou au démarrage).
        """
        updated = 0
        now     = datetime.now()

        # Pour chaque combinaison heure × jour_semaine
        for jour in range(7):
            for heure in range(24):
                rows = self._db.get_decisions_recentes(heures=24 * 30)
                # Filtrer sur ce créneau
                slot_rows = [
                    r for r in rows
                    if self._match_slot(r.get("timestamp", ""), heure, jour)
                ]
                if len(slot_rows) < MIN_SAMPLES_LEARNING:
                    continue

                presence_moy  = sum(r.get("presence", 0) for r in slot_rows) / len(slot_rows)
                temp_moy      = sum(r.get("temp_avant", 25) for r in slot_rows) / len(slot_rows)
                puissance_opt = sum(r.get("puissance_pct", 50) for r in slot_rows) / len(slot_rows)

                self._db.upsert_pattern(
                    heure_slot=heure, jour_semaine=jour,
                    presence_moy=round(presence_moy, 2),
                    temp_moy=round(temp_moy, 2),
                    puissance_opt=round(puissance_opt, 1),
                    nb_echantillons=len(slot_rows),
                )
                updated += 1

        logger.info(f"Apprentissage terminé : {updated} patterns mis à jour")
        return {"patterns_mis_a_jour": updated, "timestamp": now.isoformat()}

    def get_recommendation(self, heure: int | None = None, jour: int | None = None) -> dict:
        """
        Retourne la recommandation de puissance apprise pour le créneau actuel.
        L'agent peut s'en servir pour affiner sa décision.
        """
        now    = datetime.now()
        heure  = heure  if heure  is not None else now.hour
        jour   = jour   if jour   is not None else now.weekday()

        pattern = self._db.get_pattern(heure, jour)
        if not pattern or pattern.get("nb_echantillons", 0) < MIN_SAMPLES_LEARNING:
            return {
                "disponible":       False,
                "message":          f"Pas assez de données pour h={heure} j={jour}",
                "puissance_opt":    None,
                "presence_prevue":  None,
            }

        return {
            "disponible":       True,
            "heure_slot":       heure,
            "jour_semaine":     jour,
            "puissance_opt":    pattern["puissance_optimale"],
            "presence_prevue":  pattern["presence_moy"],
            "temp_prevue":      pattern["temp_moy"],
            "nb_echantillons":  pattern["nb_echantillons"],
            "confiance":        min(1.0, pattern["nb_echantillons"] / 50),
        }

    @staticmethod
    def _match_slot(timestamp_str: str, heure: int, jour: int) -> bool:
        try:
            dt = datetime.fromisoformat(timestamp_str)
            return dt.hour == heure and dt.weekday() == jour
        except Exception:
            return False
