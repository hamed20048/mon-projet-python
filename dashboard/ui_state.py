"""
dashboard/ui_state.py
======================
Gère l'état de l'interface en temps réel.
Mis à jour à chaque cycle par l'agent — lu par l'API dashboard.
Thread-safe grâce au verrou.
"""

import threading
from datetime import datetime
from typing import Any


class UIState:
    """
    État partagé entre l'agent (écrit) et le dashboard API (lit).
    Mise à jour atomique thread-safe.
    """

    def __init__(self):
        self._state: dict = {
            "timestamp":          datetime.now().isoformat(),
            "zones":              {},
            "resume":             "Agent en démarrage...",
            "score_confort":      0.0,
            "score_global":       0.0,
            "cout_heure_tnd":     0.0,
            "consommation_kw":    0.0,
            "tarif_actuel":       {},
            "economie_activee":   False,
            "prochain_evenement": "",
            "agent_running":      True,
            "cycle_count":        0,
            "simulation_mode":    True,
        }
        self._lock = threading.Lock()

    def update(self, new_state: dict):
        """Mise à jour atomique de l'état."""
        with self._lock:
            self._state.update(new_state)
            self._state["last_update"] = datetime.now().isoformat()

    def get(self) -> dict:
        """Lecture thread-safe de l'état complet."""
        with self._lock:
            return dict(self._state)

    def get_field(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._state.get(key, default)

    def set_field(self, key: str, value: Any):
        with self._lock:
            self._state[key] = value

    # Permet d'utiliser ui_state.update() directement depuis agent_core
    # car ui_state est un dict-like partagé
    def __getitem__(self, key):
        return self._state[key]

    def __setitem__(self, key, value):
        with self._lock:
            self._state[key] = value

    def keys(self):
        return self._state.keys()


# Instance globale partagée
_ui_state = UIState()


def get_ui_state() -> UIState:
    return _ui_state
