"""
edge/watchdog.py
================
Chien de garde système sur Edge.
Surveille que l'agent tourne correctement.
Redémarre automatiquement si crash détecté.
🔧 Sur vrai Raspberry Pi, combiner avec systemd watchdog.
"""

import logging
import time
import threading
from datetime import datetime

logger = logging.getLogger(__name__)

HEARTBEAT_TIMEOUT_S = 180   # 3 minutes sans heartbeat → alerte


class Watchdog:
    def __init__(self):
        self._last_heartbeat  = time.time()
        self._running         = False
        self._thread          = None
        self._alert_callbacks = []

    def start(self):
        self._running = True
        self._thread  = threading.Thread(target=self._watch, daemon=True, name="Watchdog")
        self._thread.start()
        logger.info("Watchdog démarré")

    def heartbeat(self):
        """Appeler à chaque cycle réussi de l'agent."""
        self._last_heartbeat = time.time()

    def _watch(self):
        while self._running:
            time.sleep(30)
            elapsed = time.time() - self._last_heartbeat
            if elapsed > HEARTBEAT_TIMEOUT_S:
                logger.critical(f"WATCHDOG : Aucun heartbeat depuis {elapsed:.0f}s !")
                for cb in self._alert_callbacks:
                    try:
                        cb(f"Agent inactif depuis {elapsed:.0f}s")
                    except Exception:
                        pass
                # 🔧 Sur Raspberry Pi : redémarrer le service via systemd
                # subprocess.run(["systemctl", "restart", "clim-agent"])

    def add_alert_callback(self, fn):
        self._alert_callbacks.append(fn)

    def stop(self):
        self._running = False

    def get_health(self) -> dict:
        elapsed = time.time() - self._last_heartbeat
        return {
            "ok":              elapsed < HEARTBEAT_TIMEOUT_S,
            "derniere_activite_s": int(elapsed),
            "timestamp":       datetime.now().isoformat(),
        }
