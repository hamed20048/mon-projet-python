"""tools/alert_system.py — Détection et envoi d'alertes."""
import logging
from datetime import datetime, timedelta
from config.thresholds import TEMP_ALARM_HAUTE, TEMP_ALARM_BASSE, ALERT_REPEAT_MIN

logger = logging.getLogger(__name__)
_last_alerts: dict[str, datetime] = {}

TOOL_SCHEMA = {
    "name": "check_alerts",
    "description": "Vérifie les anomalies (température excessive, capteur HS) et retourne les alertes actives.",
    "input_schema": {"type": "object", "properties": {}, "required": []},
}


def check_alerts(temperatures: list[dict] | None = None) -> dict:
    alertes = []
    now = datetime.now()

    if temperatures:
        for zone_data in temperatures:
            temp = zone_data.get("temperature_c")
            zid  = zone_data.get("zone_id", "?")
            if temp is None:
                continue
            if temp > TEMP_ALARM_HAUTE:
                _emit_alert(alertes, f"temp_haute_{zid}", "CRITIQUE",
                            f"Température trop élevée en {zid} : {temp}°C", now)
            if temp < TEMP_ALARM_BASSE:
                _emit_alert(alertes, f"temp_basse_{zid}", "WARNING",
                            f"Température trop basse en {zid} : {temp}°C", now)
            if zone_data.get("statut") == "erreur":
                _emit_alert(alertes, f"capteur_hs_{zid}", "WARNING",
                            f"Capteur température hors service : {zid}", now)

    return {"alertes": alertes, "nb_alertes": len(alertes), "timestamp": now.isoformat()}


def _emit_alert(liste, key, niveau, message, now):
    derniere = _last_alerts.get(key)
    if derniere and (now - derniere).total_seconds() < ALERT_REPEAT_MIN * 60:
        return   # anti-spam
    _last_alerts[key] = now
    logger.warning(f"[ALERTE {niveau}] {message}")
    liste.append({"niveau": niveau, "message": message, "key": key, "timestamp": now.isoformat()})
    # 🔧 REMPLACER : envoyer SMS/email réel ici
