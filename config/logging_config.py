"""
config/logging_config.py
=========================
Configuration centralisée du système de logging.
Utilisée par main.py et les tests.
Supporte : console colorée, fichier rotatif, niveau par module.
"""

import logging
import logging.handlers
import sys
from pathlib import Path


# ── Niveaux par module (évite le bruit des librairies) ──────────────
MODULE_LEVELS = {
    "httpx":           logging.WARNING,
    "anthropic":       logging.WARNING,
    "uvicorn":         logging.WARNING,
    "uvicorn.access":  logging.WARNING,
    "fastapi":         logging.WARNING,
    "urllib3":         logging.WARNING,
    "aiohttp":         logging.WARNING,
    # Nos modules : INFO par défaut, DEBUG si --debug
    "agent":           logging.DEBUG,
    "tools":           logging.INFO,
    "memory":          logging.INFO,
    "edge":            logging.INFO,
    "dashboard":       logging.INFO,
    "config":          logging.WARNING,
}

# ── Formatter coloré pour la console ────────────────────────────────
COLORS = {
    logging.DEBUG:    "\033[36m",    # Cyan
    logging.INFO:     "\033[32m",    # Vert
    logging.WARNING:  "\033[33m",    # Jaune
    logging.ERROR:    "\033[31m",    # Rouge
    logging.CRITICAL: "\033[35m",    # Magenta
}
RESET = "\033[0m"


class ColorFormatter(logging.Formatter):
    """Formatter avec couleurs ANSI pour la console."""

    def format(self, record: logging.LogRecord) -> str:
        color  = COLORS.get(record.levelno, "")
        record.levelname = f"{color}{record.levelname:8}{RESET}"
        return super().format(record)


def setup(
    debug:    bool = False,
    log_file: Path | None = None,
    max_bytes: int = 5 * 1024 * 1024,   # 5 Mo
    backup_count: int = 3,
) -> None:
    """
    Configure le logging pour tout le projet.

    Args:
        debug:        True = niveau DEBUG, False = INFO
        log_file:     Chemin du fichier log (None = console seulement)
        max_bytes:    Taille max avant rotation
        backup_count: Nombre de fichiers de backup
    """
    root_level = logging.DEBUG if debug else logging.INFO

    # Format des messages
    fmt_console = "%(asctime)s %(levelname)s %(name)-20s — %(message)s"
    fmt_file    = "%(asctime)s [%(levelname)s] %(name)s — %(message)s"
    datefmt     = "%H:%M:%S"

    # Handler console (coloré)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(root_level)
    console_handler.setFormatter(ColorFormatter(fmt_console, datefmt=datefmt))

    handlers: list[logging.Handler] = [console_handler]

    # Handler fichier (rotatif, si log_file fourni)
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes    = max_bytes,
            backupCount = backup_count,
            encoding    = "utf-8",
        )
        file_handler.setLevel(logging.DEBUG)   # tout dans le fichier
        file_handler.setFormatter(logging.Formatter(fmt_file, datefmt=datefmt))
        handlers.append(file_handler)

    # Configuration root logger
    logging.basicConfig(
        level    = root_level,
        handlers = handlers,
        force    = True,   # override les handlers existants
    )

    # Appliquer les niveaux par module
    for module, level in MODULE_LEVELS.items():
        effective = min(level, root_level) if debug else level
        logging.getLogger(module).setLevel(effective)

    logging.getLogger("main").info(
        f"Logging configuré — niveau={'DEBUG' if debug else 'INFO'}"
        + (f" — fichier={log_file}" if log_file else " — console uniquement")
    )


def get_logger(name: str) -> logging.Logger:
    """Raccourci pour obtenir un logger nommé."""
    return logging.getLogger(name)
