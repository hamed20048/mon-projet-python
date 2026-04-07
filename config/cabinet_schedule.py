"""
config/cabinet_schedule.py
===========================
Emploi du temps complet du cabinet médical.
L'agent utilise ces données pour ANTICIPER les besoins de climatisation
et pré-refroidir intelligemment avant l'arrivée des patients.

🔧 REMPLACER : adapter les horaires réels du cabinet
"""

from dataclasses import dataclass
from datetime import datetime, time, date
from enum import Enum
from typing import Optional


class PeriodType(Enum):
    AVANT_OUVERTURE  = "avant_ouverture"   # cabinet fermé, pré-refroidissement possible
    SALLE_ATTENTE    = "salle_attente"     # patients présents en salle d'attente
    CONSULTATION     = "consultation"      # consultations en cours
    PAUSE_DEJEUNER   = "pause_dejeuner"    # cabinet vide le midi
    APRES_FERMETURE  = "apres_fermeture"  # tout éteindre
    FERME            = "ferme"             # jour de fermeture


@dataclass
class DaySchedule:
    ouverture:         time
    fermeture:         time
    debut_pause:       Optional[time]
    fin_pause:         Optional[time]
    actif:             bool = True
    charge_patients:   str  = "normale"    # "legere" | "normale" | "lourde"


# ─────────────────────────────────────────────
# HORAIRES PAR JOUR DE LA SEMAINE
# 0=Lundi … 6=Dimanche
# 🔧 REMPLACER par les vrais horaires du cabinet
# ─────────────────────────────────────────────
HORAIRES_SEMAINE: dict[int, DaySchedule] = {
    0: DaySchedule(time(8, 0), time(18, 30), time(12, 30), time(14, 0), True, "lourde"),   # Lundi
    1: DaySchedule(time(8, 0), time(18, 30), time(12, 30), time(14, 0), True, "normale"),  # Mardi
    2: DaySchedule(time(8, 0), time(18, 30), time(12, 30), time(14, 0), True, "lourde"),   # Mercredi
    3: DaySchedule(time(8, 0), time(18, 30), time(12, 30), time(14, 0), True, "normale"),  # Jeudi
    4: DaySchedule(time(8, 0), time(17, 0),  time(12, 30), time(14, 0), True, "legere"),   # Vendredi
    5: DaySchedule(time(8, 0), time(13, 0),  None,         None,        True, "legere"),   # Samedi (demi-journée)
    6: DaySchedule(time(0, 0), time(0, 0),   None,         None,        False, "legere"),  # Dimanche FERMÉ
}

# 🔧 REMPLACER : jours fériés tunisiens (et fermetures exceptionnelles)
JOURS_FERIES_2025 = {
    date(2025, 1, 1),   # Nouvel an
    date(2025, 3, 20),  # Fête de l'Indépendance
    date(2025, 4, 9),   # Journée des martyrs
    date(2025, 5, 1),   # Fête du Travail
    date(2025, 7, 25),  # Fête de la République
    date(2025, 8, 13),  # Fête de la Femme
    date(2025, 10, 15), # Fête de l'Évacuation
}

# Minutes avant l'ouverture pour démarrer le pré-refroidissement
PRE_COOL_MINUTES = 20

# Température cible à atteindre AVANT l'arrivée des patients (salle d'attente)
TEMP_CIBLE_OUVERTURE = 24.0   # °C


def get_schedule_today() -> Optional[DaySchedule]:
    """Retourne le planning du jour actuel."""
    today = datetime.now()
    if today.date() in JOURS_FERIES_2025:
        return None   # fermé
    return HORAIRES_SEMAINE.get(today.weekday())


def get_current_period() -> dict:
    """
    Retourne la période actuelle du cabinet avec toutes les infos utiles
    pour l'agent.
    """
    now      = datetime.now()
    schedule = get_schedule_today()

    if schedule is None or not schedule.actif:
        return {
            "type":                  PeriodType.FERME.value,
            "ouverture_dans_min":    None,
            "fermeture_dans_min":    None,
            "charge":                "aucune",
            "pre_cool_actif":        False,
            "description":           "Cabinet fermé aujourd'hui",
        }

    now_time = now.time()

    # Avant ouverture
    if now_time < schedule.ouverture:
        delta_min = int(
            (datetime.combine(now.date(), schedule.ouverture) - now).total_seconds() / 60
        )
        pre_cool = delta_min <= PRE_COOL_MINUTES
        return {
            "type":               PeriodType.AVANT_OUVERTURE.value,
            "ouverture_dans_min": delta_min,
            "fermeture_dans_min": None,
            "charge":             "aucune",
            "pre_cool_actif":     pre_cool,
            "description":        f"Ouverture dans {delta_min} min" + (" — PRÉ-REFROIDISSEMENT" if pre_cool else ""),
        }

    # Après fermeture
    if now_time > schedule.fermeture:
        return {
            "type":               PeriodType.APRES_FERMETURE.value,
            "ouverture_dans_min": None,
            "fermeture_dans_min": 0,
            "charge":             "aucune",
            "pre_cool_actif":     False,
            "description":        "Cabinet fermé — éteindre tout",
        }

    # Pause déjeuner
    if schedule.debut_pause and schedule.fin_pause:
        if schedule.debut_pause <= now_time <= schedule.fin_pause:
            return {
                "type":               PeriodType.PAUSE_DEJEUNER.value,
                "ouverture_dans_min": None,
                "fermeture_dans_min": None,
                "charge":             "aucune",
                "pre_cool_actif":     False,
                "description":        "Pause déjeuner — réduire climatisation",
            }

    # Heure d'ouverture active
    delta_fermeture = int(
        (datetime.combine(now.date(), schedule.fermeture) - now).total_seconds() / 60
    )
    return {
        "type":               PeriodType.SALLE_ATTENTE.value,
        "ouverture_dans_min": 0,
        "fermeture_dans_min": delta_fermeture,
        "charge":             schedule.charge_patients,
        "pre_cool_actif":     False,
        "description":        f"Cabinet ouvert — charge {schedule.charge_patients} — ferme dans {delta_fermeture} min",
    }
