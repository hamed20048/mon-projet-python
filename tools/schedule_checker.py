"""tools/schedule_checker.py — Interface emploi du temps pour l'agent."""
from datetime import datetime
from config.cabinet_schedule import get_current_period, get_schedule_today

TOOL_SCHEMA = {
    "name": "check_schedule",
    "description": "Retourne la période actuelle du cabinet, l'heure d'ouverture/fermeture et si le pré-refroidissement doit être activé.",
    "input_schema": {"type": "object", "properties": {}, "required": []},
}

def check_schedule() -> dict:
    periode  = get_current_period()
    schedule = get_schedule_today()
    return {
        "periode_actuelle":  periode,
        "heure_ouverture":   schedule.ouverture.strftime("%H:%M") if schedule and schedule.actif else "fermé",
        "heure_fermeture":   schedule.fermeture.strftime("%H:%M") if schedule and schedule.actif else "fermé",
        "heure_actuelle":    datetime.now().strftime("%H:%M"),
        "jour_semaine":      ["Lun","Mar","Mer","Jeu","Ven","Sam","Dim"][datetime.now().weekday()],
        "timestamp":         datetime.now().isoformat(),
    }
