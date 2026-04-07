"""
edge/edge_runtime.py
=====================
Configuration de l'exécution sur un appareil Edge (Raspberry Pi / mini-PC).
Optimise les ressources limitées, configure le logging sur disque,
et vérifie la disponibilité des composants matériels.

🔧 Ce fichier est activé quand --mode=edge est passé à main.py
"""

import logging
import os
import sys
import platform
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# Caractéristiques cibles du Raspberry Pi
RPI_RAM_MIN_MB    = 256     # RAM minimale requise (Mo)
RPI_DISK_MIN_MB   = 500     # Espace disque minimum (Mo)
RPI_ARCH          = "aarch64"  # Architecture ARM 64-bit (RPi 4+)


class EdgeRuntime:
    """
    Gestionnaire de l'environnement Edge.
    Configure et vérifie les ressources disponibles.
    """

    def __init__(self):
        self._is_rpi      = self._detect_raspberry_pi()
        self._checks_done = False
        self._issues      = []

    def configure(self) -> bool:
        """
        Configure l'environnement Edge.
        Retourne True si tout est OK, False si des problèmes détectés.
        """
        logger.info("Configuration Edge Runtime...")

        self._check_python_version()
        self._check_disk_space()
        self._check_network()
        self._configure_logging_rotation()

        if self._is_rpi:
            self._configure_rpi_specifics()

        self._checks_done = True

        if self._issues:
            logger.warning(f"Edge Runtime : {len(self._issues)} problème(s) détecté(s)")
            for issue in self._issues:
                logger.warning(f"  ⚠️  {issue}")
            return False

        logger.info("Edge Runtime configuré avec succès")
        return True

    def get_system_info(self) -> dict:
        """Retourne les infos système pour le monitoring."""
        import shutil
        disk  = shutil.disk_usage("/")
        info  = {
            "plateforme":   platform.platform(),
            "architecture": platform.machine(),
            "python":       platform.python_version(),
            "est_rpi":      self._is_rpi,
            "disque_libre_mb": disk.free // (1024 * 1024),
            "timestamp":    datetime.now().isoformat(),
        }

        # RAM disponible (Linux uniquement)
        try:
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemAvailable"):
                        info["ram_libre_mb"] = int(line.split()[1]) // 1024
                        break
        except Exception:
            info["ram_libre_mb"] = None

        # Température CPU (Raspberry Pi)
        if self._is_rpi:
            try:
                with open("/sys/class/thermal/thermal_zone0/temp") as f:
                    info["temp_cpu_c"] = int(f.read().strip()) / 1000
            except Exception:
                info["temp_cpu_c"] = None

        return info

    # ─────────────────────────────────────────────
    # VÉRIFICATIONS INTERNES
    # ─────────────────────────────────────────────
    def _detect_raspberry_pi(self) -> bool:
        """Détecte si on tourne sur un Raspberry Pi."""
        try:
            with open("/proc/device-tree/model", "r") as f:
                return "raspberry pi" in f.read().lower()
        except Exception:
            return platform.machine() in ("aarch64", "armv7l", "armv6l")

    def _check_python_version(self):
        major, minor = sys.version_info.major, sys.version_info.minor
        if major < 3 or (major == 3 and minor < 10):
            self._issues.append(f"Python 3.10+ requis (actuel: {major}.{minor})")

    def _check_disk_space(self):
        import shutil
        disk      = shutil.disk_usage("/")
        free_mb   = disk.free // (1024 * 1024)
        if free_mb < RPI_DISK_MIN_MB:
            self._issues.append(
                f"Espace disque insuffisant : {free_mb}Mo libre (minimum {RPI_DISK_MIN_MB}Mo)"
            )
        else:
            logger.debug(f"Espace disque : {free_mb}Mo libre — OK")

    def _check_network(self):
        """Vérifie la connectivité réseau pour l'API Anthropic."""
        import socket
        try:
            socket.create_connection(("api.anthropic.com", 443), timeout=5)
            logger.debug("Connectivité Anthropic API — OK")
        except OSError:
            self._issues.append(
                "Pas de connectivité vers api.anthropic.com — mode fallback sera actif"
            )

    def _configure_logging_rotation(self):
        """Configure la rotation des logs pour éviter de remplir le disque."""
        import logging.handlers
        from config.settings import LOGS_DIR

        log_file = LOGS_DIR / "agent.log"
        handler  = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes    = 5 * 1024 * 1024,   # 5 Mo max par fichier
            backupCount = 3,                   # garder 3 anciens fichiers
            encoding    = "utf-8",
        )
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s — %(message)s"
        ))
        logging.getLogger().addHandler(handler)
        logger.debug(f"Log rotatif configuré : {log_file}")

    def _configure_rpi_specifics(self):
        """
        Configurations spécifiques Raspberry Pi.
        🔧 REMPLACER : activer selon le matériel disponible
        """
        logger.info("Configuration Raspberry Pi spécifique...")

        # Désactiver les warnings GPIO si pas de GPIO disponible
        os.environ.setdefault("GPIOZERO_PIN_FACTORY", "mock")

        # Réduire la fréquence GC pour économiser CPU
        import gc
        gc.set_threshold(700, 10, 10)   # moins agressif que par défaut

        logger.info("Raspberry Pi configuré")


# Instance singleton
_runtime: EdgeRuntime | None = None


def get_edge_runtime() -> EdgeRuntime:
    global _runtime
    if _runtime is None:
        _runtime = EdgeRuntime()
    return _runtime


def configure_edge() -> bool:
    """Point d'entrée pour main.py en mode edge."""
    runtime = get_edge_runtime()
    ok      = runtime.configure()
    info    = runtime.get_system_info()
    logger.info(f"Système : {info.get('plateforme', '?')} | "
                f"RAM libre : {info.get('ram_libre_mb', '?')}Mo | "
                f"Disque libre : {info.get('disque_libre_mb', '?')}Mo")
    if info.get("temp_cpu_c"):
        logger.info(f"Température CPU : {info['temp_cpu_c']:.1f}°C")
    return ok
