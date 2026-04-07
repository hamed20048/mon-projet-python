"""
agent/agent_core.py
====================
Coordinateur principal de l'agent.
Orchestre la boucle, le planning, l'apprentissage et le dashboard.
"""

import logging
import threading
import time
from datetime import datetime

import config.settings as settings
from memory.long_term      import LongTermMemory
from agent.agent_loop      import AgentLoop
from dashboard.ui_state    import UIState, get_ui_state
from edge.watchdog         import Watchdog

logger = logging.getLogger(__name__)

LEARNING_EVERY_N_CYCLES = 50   # relancer l'apprentissage tous les N cycles


class AgentCore:
    """
    Classe principale. Une seule instance tourne en production.
    Lance la boucle agentique dans un thread séparé.
    """

    def __init__(self):
        self._db            = LongTermMemory()
        self._ui_state      = get_ui_state()       # UIState singleton thread-safe
        self._watchdog      = Watchdog()
        self._loop          = AgentLoop(
            db                   = self._db,
            ui_state_ref         = self._ui_state,
            watchdog_heartbeat_cb = self._watchdog.heartbeat,
        )
        self._running       = False
        self._thread        = None
        self._cycle_count   = 0
        self._last_error    = None
        logger.info("AgentCore initialisé")

    # ─────────────────────────────────────────────────────────────────
    # DÉMARRAGE / ARRÊT
    # ─────────────────────────────────────────────────────────────────
    def start(self):
        """Démarre la boucle agentique dans un thread daemon."""
        if self._running:
            logger.warning("Agent déjà en cours d'exécution")
            return
        self._running = True
        self._watchdog.start()
        self._thread  = threading.Thread(
            target = self._main_loop,
            name   = "AgentClimLoop",
            daemon = True,
        )
        self._thread.start()
        logger.info(f"Agent démarré — intervalle = {settings.LOOP_INTERVAL_SECONDS}s")

    def stop(self):
        """Arrêt propre de l'agent."""
        logger.info("Arrêt de l'agent demandé...")
        self._running = False
        self._watchdog.stop()
        if self._thread:
            self._thread.join(timeout=10)
        logger.info("Agent arrêté proprement")

    # ─────────────────────────────────────────────────────────────────
    # BOUCLE PRINCIPALE
    # ─────────────────────────────────────────────────────────────────
    def _main_loop(self):
        logger.info("━━━ Boucle principale démarrée ━━━")
        while self._running:
            cycle_start = time.time()

            try:
                rapport = self._loop.run_one_cycle()
                self._cycle_count += 1

                # Mettre à jour les champs agent_running et cycle_count dans UIState
                self._ui_state.set_field("agent_running",  True)
                self._ui_state.set_field("cycle_count",    self._cycle_count)
                self._ui_state.set_field("simulation_mode", settings.SIMULATION_MODE)

                statut = rapport.get("statut", "?")
                score  = rapport.get("score_global", 0)
                logger.info(
                    f"Cycle #{self._cycle_count} terminé — "
                    f"statut={statut} score={score:.2f}"
                )

                # Apprentissage périodique des patterns
                if self._cycle_count % LEARNING_EVERY_N_CYCLES == 0:
                    logger.info("Déclenchement apprentissage périodique...")
                    self._loop.trigger_learning()

            except Exception as e:
                self._last_error = str(e)
                self._ui_state.set_field("last_error", str(e))
                logger.exception(f"Erreur inattendue cycle #{self._cycle_count} : {e}")

            # Attendre jusqu'au prochain cycle (ajusté au temps d'exécution)
            elapsed = time.time() - cycle_start
            wait    = max(0, settings.LOOP_INTERVAL_SECONDS - elapsed)
            logger.debug(f"Prochain cycle dans {wait:.1f}s")
            time.sleep(wait)

    # ─────────────────────────────────────────────────────────────────
    # ÉTAT ET STATISTIQUES
    # ─────────────────────────────────────────────────────────────────
    def get_status(self) -> dict:
        """Retourne l'état complet de l'agent (utilisé par le dashboard)."""
        return {
            "running":          self._running,
            "cycle_count":      self._cycle_count,
            "last_error":       self._last_error,
            "watchdog":         self._watchdog.get_health(),
            "ui_state":         self._ui_state.get(),
            "timestamp":        datetime.now().isoformat(),
            "loop_interval_s":  settings.LOOP_INTERVAL_SECONDS,
            "simulation_mode":  settings.SIMULATION_MODE,
        }

    def get_db(self) -> LongTermMemory:
        return self._db

    def get_ui_state(self) -> UIState:
        return self._ui_state

    def trigger_learning_now(self) -> dict:
        """Force l'apprentissage immédiatement (via API dashboard)."""
        return self._loop.trigger_learning()
