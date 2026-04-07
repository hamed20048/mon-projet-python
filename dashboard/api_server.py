"""
dashboard/api_server.py
========================
Serveur API REST léger (FastAPI) pour le dashboard web.
Tourne en parallèle de l'agent dans un thread séparé.
Accès : http://localhost:8000
Docs  : http://localhost:8000/docs  (Swagger auto-généré)
"""

import logging
import threading
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from agent.agent_core import AgentCore

logger = logging.getLogger(__name__)

# Référence globale à l'agent (injectée au démarrage)
_agent_ref: "AgentCore | None" = None


def set_agent(agent: "AgentCore"):
    global _agent_ref
    _agent_ref = agent


def create_app():
    """Crée et retourne l'application FastAPI."""
    try:
        from fastapi import FastAPI, HTTPException, Query
        from fastapi.middleware.cors import CORSMiddleware
        from fastapi.responses import PlainTextResponse
        from pydantic import BaseModel
    except ImportError:
        logger.warning("FastAPI non installé — dashboard désactivé")
        return None

    app = FastAPI(
        title       = "CLIM-AI — Cabinet Médical Dashboard",
        description = "API de surveillance et contrôle de l'agent de climatisation",
        version     = "1.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins  = ["*"],
        allow_methods  = ["*"],
        allow_headers  = ["*"],
    )

    # ── Modèles Pydantic ─────────────────────────────────────────────
    class OverrideRequest(BaseModel):
        actif:     bool
        duree_min: int = 30
        raison:    str = "Demande dashboard"

    # ── Endpoints ────────────────────────────────────────────────────

    # Servir le dashboard HTML statique
    from pathlib import Path
    static_dir = Path(__file__).parent / "static"
    if static_dir.exists():
        try:
            from fastapi.staticfiles import StaticFiles
            from fastapi.responses import FileResponse
            app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

            @app.get("/", include_in_schema=False)
            def dashboard_html():
                """Dashboard HTML principal."""
                return FileResponse(str(static_dir / "index.html"))
        except Exception as e:
            logger.warning(f"Fichiers statiques non montés : {e}")

            @app.get("/", tags=["Général"])
            def root():
                return {
                    "service":   "CLIM-AI Cabinet Dashboard",
                    "version":   "1.0.0",
                    "docs":      "/docs",
                    "timestamp": datetime.now().isoformat(),
                }
    else:
        @app.get("/", tags=["Général"])
        def root():
            return {
                "service":   "CLIM-AI Cabinet Dashboard",
                "version":   "1.0.0",
                "docs":      "/docs",
                "timestamp": datetime.now().isoformat(),
            }

    @app.get("/health", tags=["Général"])
    def health():
        """Health check pour Docker / monitoring."""
        running = _agent_ref.get_status()["running"] if _agent_ref else False
        return {
            "statut":    "ok" if running else "degraded",
            "agent_ok":  running,
            "timestamp": datetime.now().isoformat(),
        }

    @app.get("/status", tags=["Agent"])
    def status():
        """État complet de l'agent : zones, scores, tarif, cycle actuel."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        return _agent_ref.get_status()

    @app.get("/zones", tags=["Agent"])
    def zones():
        """État temps réel de chaque zone (température, présence, mode clim)."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        ui = _agent_ref.get_ui_state().get()
        return {
            "zones":     ui.get("zones", {}),
            "timestamp": ui.get("timestamp", datetime.now().isoformat()),
        }

    @app.get("/history", tags=["Historique"])
    def history(heures: int = Query(24, ge=1, le=720)):
        """Historique des décisions des N dernières heures (max 720h = 30 jours)."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        decisions = _agent_ref.get_db().get_decisions_recentes(heures=heures)
        return {
            "heures_demandees": heures,
            "nb_decisions":     len(decisions),
            "decisions":        decisions,
        }

    @app.get("/stats", tags=["Statistiques"])
    def stats(jours: int = Query(7, ge=1, le=90)):
        """Statistiques de consommation et de confort sur N jours."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        from dashboard.stats_engine import StatsEngine
        engine = StatsEngine(_agent_ref.get_db())
        return engine.get_full_stats()

    @app.get("/stats/kpi", tags=["Statistiques"])
    def stats_kpi():
        """4 KPIs principaux : économie, coût, confort, décisions."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        from dashboard.stats_engine import StatsEngine
        engine = StatsEngine(_agent_ref.get_db())
        return engine.get_kpi_summary()

    @app.get("/report/monthly", tags=["Rapports"])
    def monthly_report():
        """Rapport mensuel texte (économies, confort, anomalies)."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        from dashboard.report_gen import ReportGenerator
        gen  = ReportGenerator(_agent_ref.get_db())
        text = gen.generate_monthly_text()
        return PlainTextResponse(content=text)

    @app.get("/report/csv/decisions", tags=["Rapports"])
    def csv_decisions(jours: int = Query(7, ge=1, le=90)):
        """Export CSV des décisions pour Excel."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        from dashboard.report_gen import ReportGenerator
        gen = ReportGenerator(_agent_ref.get_db())
        csv = gen.export_decisions_csv(heures=jours * 24)
        return PlainTextResponse(content=csv, media_type="text/csv")

    @app.get("/report/csv/consumption", tags=["Rapports"])
    def csv_consumption(jours: int = Query(30, ge=1, le=365)):
        """Export CSV de la consommation par heure."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        from dashboard.report_gen import ReportGenerator
        gen = ReportGenerator(_agent_ref.get_db())
        csv = gen.export_consumption_csv(jours=jours)
        return PlainTextResponse(content=csv, media_type="text/csv")

    @app.post("/manual/override", tags=["Contrôle"])
    def manual_override(req: OverrideRequest):
        """Active ou désactive le contrôle manuel (suspend l'agent)."""
        from tools.manual_override import set_override
        set_override(req.actif, req.duree_min, raison=req.raison)
        return {
            "override_actif": req.actif,
            "duree_min":      req.duree_min,
            "raison":         req.raison,
            "timestamp":      datetime.now().isoformat(),
        }

    @app.post("/clim/command", tags=["Contrôle"])
    def clim_command(zone_id: str, puissance_pct: int, mode: str):
        """Envoie une commande directe à la climatisation (override immédiat)."""
        from tools.clim_controller import control_clim
        from tools.manual_override import set_override
        # Activer l'override pour que l'agent ne contre-commande pas immédiatement
        set_override(True, duree_min=5, raison="Commande directe dashboard")
        result = control_clim(zone_id, puissance_pct, mode)
        return result

    @app.post("/learning/trigger", tags=["Agent"])
    def trigger_learning():
        """Force l'apprentissage des patterns immédiatement."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        return _agent_ref.trigger_learning_now()

    @app.get("/watchdog", tags=["Agent"])
    def watchdog_health():
        """État du chien de garde système."""
        if not _agent_ref:
            raise HTTPException(status_code=503, detail="Agent non initialisé")
        return _agent_ref.get_status().get("watchdog", {})

    @app.get("/tarif/actuel", tags=["Énergie"])
    def tarif_actuel():
        """Tarif électrique en cours et coût estimé."""
        from config.energy_tariffs import get_tarif_actuel, calcul_cout_horaire
        tarif = get_tarif_actuel()
        return {
            "tarif":          tarif,
            "cout_100pct_tnd_par_heure": calcul_cout_horaire(100),
            "timestamp":      datetime.now().isoformat(),
        }

    @app.get("/schedule/now", tags=["Planning"])
    def schedule_now():
        """Période actuelle du cabinet et infos de planning."""
        from tools.schedule_checker import check_schedule
        return check_schedule()

    return app


def start_api_server(agent: "AgentCore"):
    """Démarre le serveur API dans un thread daemon."""
    set_agent(agent)
    app = create_app()
    if not app:
        return

    def _run():
        try:
            import uvicorn
            from config.settings import API_HOST, API_PORT
            uvicorn.run(app, host=API_HOST, port=API_PORT, log_level="warning")
        except Exception as e:
            logger.error(f"Erreur serveur API : {e}")

    t = threading.Thread(target=_run, name="DashboardAPI", daemon=True)
    t.start()
    from config.settings import API_HOST, API_PORT
    logger.info(f"Dashboard API démarré : http://{API_HOST}:{API_PORT}")
    logger.info(f"Documentation Swagger : http://{API_HOST}:{API_PORT}/docs")
