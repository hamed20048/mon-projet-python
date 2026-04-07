"""
main.py
========
Point d'entrée principal de l'agent de climatisation intelligente.
Lance l'agent + le dashboard API en parallèle.

Usage :
    python main.py                    # mode simulation (défaut)
    python main.py --mode=edge        # mode production Raspberry Pi
    python main.py --debug            # logs détaillés
    python main.py --learn            # forcer l'apprentissage et quitter
    python main.py --no-dashboard     # sans dashboard API
    python main.py --test-cycle       # exécuter 1 cycle et afficher le résultat
"""

import argparse
import logging
import os
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

# Créer les répertoires nécessaires avant tout import
Path("data").mkdir(exist_ok=True)
Path("logs").mkdir(exist_ok=True)


# ─────────────────────────────────────────────
# CONFIGURATION DES LOGS
# ─────────────────────────────────────────────
def setup_logging(debug: bool = False):
    level   = logging.DEBUG if debug else logging.INFO
    fmt     = "%(asctime)s [%(levelname)s] %(name)s — %(message)s"
    datefmt = "%H:%M:%S"

    handlers = [logging.StreamHandler(sys.stdout)]
    try:
        handlers.append(
            logging.FileHandler("logs/agent.log", encoding="utf-8")
        )
    except Exception:
        pass

    logging.basicConfig(level=level, format=fmt, datefmt=datefmt, handlers=handlers)

    # Réduire le bruit des librairies externes
    for lib in ("httpx", "anthropic", "uvicorn", "uvicorn.access", "fastapi"):
        logging.getLogger(lib).setLevel(logging.WARNING)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description = "CLIM-AI — Agent de climatisation intelligente pour cabinet médical",
        formatter_class = argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--mode", default="simulation", choices=["simulation", "edge"],
        help="simulation = données fictives | edge = vrais capteurs Raspberry Pi",
    )
    parser.add_argument("--debug",        action="store_true", help="Logs détaillés")
    parser.add_argument("--learn",        action="store_true", help="Apprentissage et quitter")
    parser.add_argument("--no-dashboard", action="store_true", help="Désactiver l'API dashboard")
    parser.add_argument("--test-cycle",   action="store_true", help="1 cycle test et quitter")
    args = parser.parse_args()

    # ── Configurer avant TOUT import dépendant ──────────────────────
    import config.settings as settings
    settings.SIMULATION_MODE = (args.mode == "simulation")
    settings.DEBUG_MODE      = args.debug

    setup_logging(args.debug)
    logger = logging.getLogger("main")

    logger.info("━" * 58)
    logger.info("  CLIM-AI — Agent Climatisation Cabinet Médical")
    logger.info(f"  Mode        : {'SIMULATION' if settings.SIMULATION_MODE else 'EDGE (Production)'}")
    logger.info(f"  Debug       : {'Activé' if args.debug else 'Désactivé'}")
    logger.info(f"  Dashboard   : {'Désactivé' if args.no_dashboard else f'http://localhost:{settings.API_PORT}'}")
    logger.info(f"  Démarrage   : {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    logger.info("━" * 58)

    # ── Vérification clé API ────────────────────────────────────────
    if not settings.ANTHROPIC_API_KEY:
        logger.error("ANTHROPIC_API_KEY manquante dans .env — arrêt")
        sys.exit(1)

    # ── Configuration Edge (Raspberry Pi) ───────────────────────────
    if args.mode == "edge":
        from edge.edge_runtime import configure_edge
        ok = configure_edge()
        if not ok:
            logger.warning("Edge runtime : problèmes détectés — continuer quand même")

    # ── Import tardif (après config) ────────────────────────────────
    from agent.agent_core     import AgentCore
    from dashboard.api_server import start_api_server

    # ── Initialisation de l'agent ───────────────────────────────────
    logger.info("Initialisation de l'agent...")
    agent = AgentCore()

    # ── Mode apprentissage seul ─────────────────────────────────────
    if args.learn:
        logger.info("Mode apprentissage — exécution unique et sortie")
        result = agent.trigger_learning_now()
        logger.info(f"Résultat : {result}")
        sys.exit(0)

    # ── Mode test : 1 seul cycle ────────────────────────────────────
    if args.test_cycle:
        logger.info("Mode test — exécution d'un seul cycle")
        from memory.long_term   import LongTermMemory
        from agent.agent_loop   import AgentLoop
        db   = LongTermMemory()
        ui   = {}
        loop = AgentLoop(db, ui)
        rapport = loop.run_one_cycle()
        logger.info(f"Résultat du cycle test : {rapport}")
        import json
        print("\n" + "=" * 50)
        print("RÉSULTAT CYCLE TEST :")
        print(json.dumps(rapport, indent=2, ensure_ascii=False, default=str))
        print("=" * 50)
        sys.exit(0)

    # ── Démarrer le dashboard API ───────────────────────────────────
    if not args.no_dashboard:
        start_api_server(agent)

    # ── Démarrer l'agent ────────────────────────────────────────────
    agent.start()
    logger.info("Agent en cours d'exécution")

    # ── Gestion propre des signaux d'arrêt ──────────────────────────
    def shutdown(sig, frame):
        logger.info(f"Signal {sig} reçu — arrêt propre en cours...")
        agent.stop()
        logger.info("Au revoir.")
        sys.exit(0)

    signal.signal(signal.SIGINT,  shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # ── Informations démarrage ──────────────────────────────────────
    logger.info("━" * 58)
    if not args.no_dashboard:
        logger.info(f"  Dashboard   : http://localhost:{settings.API_PORT}")
        logger.info(f"  Swagger     : http://localhost:{settings.API_PORT}/docs")
        logger.info(f"  Statut API  : http://localhost:{settings.API_PORT}/status")
    logger.info(f"  Intervalle  : décision toutes les {settings.LOOP_INTERVAL_SECONDS}s")
    logger.info("  Arrêt       : Ctrl+C")
    logger.info("━" * 58)

    # ── Boucle principale du processus ─────────────────────────────
    while True:
        time.sleep(10)


if __name__ == "__main__":
    main()
