"""
agent/stop_guard.py
====================
Gardien de sécurité de la boucle agentique.
Empêche la boucle de tourner à l'infini ou de coûter trop cher.
Gère le mode dégradé si le LLM est inaccessible.
"""

import logging
import time
from datetime import datetime
from config.settings import MAX_ITERATIONS, MAX_LOOP_SECONDS

logger = logging.getLogger(__name__)


class StopGuard:
    def __init__(self):
        self._iteration          = 0
        self._start_time: float  = 0.0
        self._errors_consecutifs = 0
        self._max_errors         = 3
        self._fallback_actif     = False

    def reset(self):
        """Appeler au début de chaque cycle."""
        self._iteration  = 0
        self._start_time = time.time()

    def iteration(self):
        """Incrémenter le compteur à chaque appel LLM."""
        self._iteration += 1

    def should_stop(self) -> tuple[bool, str]:
        """
        Retourne (True, raison) si la boucle doit s'arrêter.
        Retourne (False, "") pour continuer.
        """
        # Garde 1 : max itérations
        if self._iteration >= MAX_ITERATIONS:
            return True, f"Max itérations atteint ({MAX_ITERATIONS})"

        # Garde 2 : timeout global du cycle
        elapsed = time.time() - self._start_time
        if elapsed > MAX_LOOP_SECONDS:
            return True, f"Timeout cycle ({elapsed:.1f}s > {MAX_LOOP_SECONDS}s)"

        return False, ""

    def register_error(self, error: Exception) -> bool:
        """
        Enregistre une erreur. Retourne True si fallback doit s'activer.
        """
        self._errors_consecutifs += 1
        logger.error(f"Erreur cycle [{self._errors_consecutifs}/{self._max_errors}] : {error}")
        if self._errors_consecutifs >= self._max_errors:
            self._fallback_actif = True
            logger.critical("FALLBACK MODE ACTIVÉ — LLM inaccessible")
            return True
        return False

    def register_success(self):
        """Réinitialise le compteur d'erreurs après un cycle réussi."""
        self._errors_consecutifs = 0
        self._fallback_actif     = False

    @property
    def fallback_actif(self) -> bool:
        return self._fallback_actif

    @property
    def iteration_count(self) -> int:
        return self._iteration
