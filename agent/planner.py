"""
agent/planner.py
================
Module de planification : anticipe les besoins futurs de climatisation.
Calcule quand démarrer le pré-refroidissement, prédit la charge thermique,
et construit un plan d'action sur les 2 prochaines heures.

C'est ce qui rend l'agent vraiment PROACTIF plutôt que réactif.
"""

import logging
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Optional

from config.cabinet_schedule import (
    get_current_period, get_schedule_today, PeriodType, PRE_COOL_MINUTES
)
from config.thresholds import (
    TEMP_CONFORT_MAX, TEMP_PRECOOL_DELTA, POWER_ECO_MAX
)
from config.energy_tariffs import get_tarif_actuel
from memory.long_term import LongTermMemory
from memory.pattern_learner import PatternLearner

logger = logging.getLogger(__name__)


@dataclass
class PlanAction:
    """Une action planifiée dans le futur."""
    heure_cible:    str      # ex: "08:45"
    type_action:    str      # "precool" | "reduce" | "off" | "maintain"
    puissance_cible: int     # puissance recommandée en %
    mode:           str      # COOL | OFF | ECO
    raison:         str      # explication lisible
    priorite:       int      # 1=urgent, 2=normal, 3=optionnel
    duree_min:      int      # durée estimée de l'action


@dataclass
class Plan:
    """Plan d'action pour les 2 prochaines heures."""
    actions:             list[PlanAction]
    resume:              str
    precool_necessaire:  bool
    precool_dans_min:    Optional[int]
    charge_prevue:       str    # "legere" | "normale" | "lourde"
    temp_prevue:         float  # température prévue dans 1h
    tarif_prochain:      str    # tarif dans 30 min
    recommandation:      str    # conseil global en une phrase


class Planner:
    """
    Planificateur intelligent basé sur :
    - L'emploi du temps du cabinet
    - Les patterns historiques appris
    - Les tarifs électriques
    - La météo (température extérieure)
    """

    def __init__(self, db: LongTermMemory):
        self._db      = db
        self._learner = PatternLearner(db)

    # ──────────────────────────────────────────────────────────────
    # MÉTHODE PRINCIPALE
    # ──────────────────────────────────────────────────────────────
    def build_plan(
        self,
        temp_actuelle:  float,
        temp_exterieure: float,
        presence_totale: int,
    ) -> Plan:
        """
        Construit le plan d'action pour les 2 prochaines heures.
        Appelé par le context_builder pour enrichir le prompt LLM.
        """
        now     = datetime.now()
        periode = get_current_period()
        tarif   = get_tarif_actuel()

        actions = []

        # ── 1. Pré-refroidissement avant ouverture ──────────────
        precool_info = self._check_precool_needed(
            periode, temp_actuelle, temp_exterieure
        )
        if precool_info["necessaire"]:
            actions.append(PlanAction(
                heure_cible   = precool_info["heure_start"],
                type_action   = "precool",
                puissance_cible = precool_info["puissance"],
                mode          = "COOL",
                raison        = precool_info["raison"],
                priorite      = 1,
                duree_min     = PRE_COOL_MINUTES,
            ))

        # ── 2. Gestion de la pause déjeuner ─────────────────────
        schedule = get_schedule_today()
        if schedule and schedule.debut_pause:
            min_avant_pause = self._minutes_until(schedule.debut_pause)
            if 0 < min_avant_pause <= 30:
                actions.append(PlanAction(
                    heure_cible    = schedule.debut_pause.strftime("%H:%M"),
                    type_action    = "reduce",
                    puissance_cible = 20,
                    mode           = "ECO",
                    raison         = f"Pause déjeuner dans {min_avant_pause} min → réduire",
                    priorite       = 2,
                    duree_min      = 90,
                ))

        # ── 3. Anticipation pic d'après-midi (14h-17h) ──────────
        heure = now.hour
        if 12 <= heure < 14:
            charge_pm = self._predict_afternoon_charge()
            if charge_pm == "lourde":
                actions.append(PlanAction(
                    heure_cible    = "14:00",
                    type_action    = "precool",
                    puissance_cible = 60,
                    mode           = "COOL",
                    raison         = "Pic d'après-midi prévu — pré-refroidissement",
                    priorite       = 2,
                    duree_min      = 30,
                ))

        # ── 4. Fermeture approchante ────────────────────────────
        if schedule and schedule.actif:
            min_avant_fermeture = self._minutes_until(schedule.fermeture)
            if 0 < min_avant_fermeture <= 20:
                actions.append(PlanAction(
                    heure_cible    = schedule.fermeture.strftime("%H:%M"),
                    type_action    = "off",
                    puissance_cible = 0,
                    mode           = "OFF",
                    raison         = f"Fermeture dans {min_avant_fermeture} min → préparer arrêt",
                    priorite       = 1,
                    duree_min      = min_avant_fermeture,
                ))

        # ── 5. Opportunité tarif creux ───────────────────────────
        if tarif["cle"] == "heure_creuse" and temp_actuelle > 23:
            actions.append(PlanAction(
                heure_cible    = now.strftime("%H:%M"),
                type_action    = "precool",
                puissance_cible = 50,
                mode           = "COOL",
                raison         = "Tarif creux actif — optimiser maintenant",
                priorite       = 3,
                duree_min      = 60,
            ))

        # ── Calculs finaux du plan ───────────────────────────────
        temp_prevue     = self._predict_temperature(temp_actuelle, temp_exterieure, heure)
        charge_prevue   = self._predict_afternoon_charge() if heure < 14 else "normale"
        tarif_prochain  = self._predict_next_tarif()

        plan = Plan(
            actions            = sorted(actions, key=lambda a: a.priorite),
            resume             = self._build_resume(actions, periode),
            precool_necessaire = precool_info["necessaire"],
            precool_dans_min   = precool_info.get("dans_min"),
            charge_prevue      = charge_prevue,
            temp_prevue        = temp_prevue,
            tarif_prochain     = tarif_prochain,
            recommandation     = self._build_recommandation(
                temp_actuelle, tarif, presence_totale, periode
            ),
        )

        logger.debug(f"Plan construit : {len(plan.actions)} actions, précool={plan.precool_necessaire}")
        return plan

    def to_prompt_text(self, plan: Plan) -> str:
        """Formate le plan en texte injectablo dans le prompt LLM."""
        lines = [
            "## Plan d'anticipation (2 prochaines heures)",
            f"- Charge prévue : {plan.charge_prevue}",
            f"- Température prévue dans 1h : {plan.temp_prevue:.1f}°C",
            f"- Tarif électrique dans 30min : {plan.tarif_prochain}",
            f"- Recommandation globale : {plan.recommandation}",
        ]
        if plan.precool_necessaire:
            lines.append(
                f"- ⚡ PRÉ-REFROIDISSEMENT RECOMMANDÉ dans {plan.precool_dans_min} min"
            )
        if plan.actions:
            lines.append("- Actions planifiées :")
            for a in plan.actions:
                lines.append(
                    f"  [{a.heure_cible}] {a.type_action.upper()} → "
                    f"{a.mode} {a.puissance_cible}% | {a.raison}"
                )
        return "\n".join(lines)

    # ──────────────────────────────────────────────────────────────
    # MÉTHODES INTERNES
    # ──────────────────────────────────────────────────────────────
    def _check_precool_needed(
        self, periode: dict, temp_actuelle: float, temp_ext: float
    ) -> dict:
        """Détermine si un pré-refroidissement est nécessaire."""
        now      = datetime.now()
        schedule = get_schedule_today()

        # Pas de pré-cool si cabinet fermé ou déjà ouvert
        if not schedule or not schedule.actif:
            return {"necessaire": False}

        min_avant_ouv = self._minutes_until(schedule.ouverture)

        # Fenêtre de pré-cool : entre 5 et PRE_COOL_MINUTES avant l'ouverture
        if not (5 <= min_avant_ouv <= PRE_COOL_MINUTES + 10):
            return {"necessaire": False}

        # Pré-cool utile si temp > cible ou chaleur externe importante
        besoin_thermique = (
            temp_actuelle > (TEMP_CONFORT_MAX - TEMP_PRECOOL_DELTA)
            or temp_ext > 28
        )
        if not besoin_thermique:
            return {"necessaire": False}

        # Calculer l'heure de début idéale
        heure_start = (
            datetime.combine(now.date(), schedule.ouverture)
            - timedelta(minutes=PRE_COOL_MINUTES)
        )
        puissance = min(70, int(30 + (temp_actuelle - TEMP_CONFORT_MAX + 2) * 10))
        puissance = max(30, puissance)

        return {
            "necessaire":  True,
            "dans_min":    min_avant_ouv,
            "heure_start": heure_start.strftime("%H:%M"),
            "puissance":   puissance,
            "raison": (
                f"Ouverture dans {min_avant_ouv} min, "
                f"temp={temp_actuelle:.1f}°C, ext={temp_ext:.1f}°C"
            ),
        }

    def _predict_temperature(
        self, temp_actuelle: float, temp_ext: float, heure: int
    ) -> float:
        """Prédit la température intérieure dans 1 heure."""
        # Modèle simple : influence externe + tendance horaire
        import math
        delta_ext    = temp_ext - temp_actuelle
        tendance_ext = delta_ext * 0.15   # 15% de transfert par heure

        # Pic naturel en début d'après-midi
        pic_apm      = 0.5 * math.sin(math.pi * max(0, heure - 12) / 6) if 12 <= heure <= 18 else 0

        # Apport personnes (estimation)
        apport_pres  = 0.3 if 9 <= heure <= 12 or 14 <= heure <= 17 else 0

        return round(temp_actuelle + tendance_ext + pic_apm + apport_pres, 1)

    def _predict_afternoon_charge(self) -> str:
        """Prédit la charge patients de l'après-midi depuis l'historique."""
        now     = datetime.now()
        pattern = self._learner.get_recommendation(heure=15, jour=now.weekday())
        if not pattern.get("disponible"):
            return "normale"
        presence = pattern.get("presence_prevue", 2)
        if presence >= 4:
            return "lourde"
        if presence >= 2:
            return "normale"
        return "legere"

    def _predict_next_tarif(self) -> str:
        """Prédit le tarif dans 30 minutes."""
        from config.energy_tariffs import PLAGES_HORAIRES, TARIFS
        future     = datetime.now() + timedelta(minutes=30)
        fh, fm     = future.hour, future.minute
        future_min = fh * 60 + fm
        for (dh, dm), (eh, em), cle in PLAGES_HORAIRES:
            debut = dh * 60 + dm
            fin   = eh * 60 + em
            if fin < debut:
                if future_min >= debut or future_min < fin:
                    return TARIFS[cle].nom
            elif debut <= future_min < fin:
                return TARIFS[cle].nom
        return "heure normale"

    def _build_resume(self, actions: list[PlanAction], periode: dict) -> str:
        if not actions:
            return f"Aucune action planifiée — {periode.get('description', '')}"
        top = actions[0]
        return f"{len(actions)} action(s) planifiée(s) — priorité : {top.raison}"

    def _build_recommandation(
        self, temp: float, tarif: dict, presence: int, periode: dict
    ) -> str:
        type_p = periode.get("type", "")
        if type_p in (PeriodType.FERME.value, PeriodType.APRES_FERMETURE.value):
            return "Cabinet fermé — tout éteindre pour économiser"
        if type_p == PeriodType.PAUSE_DEJEUNER.value:
            return "Pause — réduire à 20% ECO pendant l'absence"
        if tarif["cle"] == "heure_creuse" and temp > 23:
            return "Tarif creux : profiter pour pré-refroidir maintenant"
        if tarif["cle"] == "heure_pointe" and presence == 0:
            return "Tarif élevé + personne absent : mode ECO minimum"
        if temp > TEMP_CONFORT_MAX:
            return f"Temp {temp:.1f}°C trop élevée : augmenter la puissance"
        return "Situation nominale — maintenir le confort actuel"

    @staticmethod
    def _minutes_until(t) -> int:
        """Minutes restantes avant une heure cible aujourd'hui."""
        now    = datetime.now()
        target = datetime.combine(now.date(), t)
        delta  = (target - now).total_seconds() / 60
        return int(delta)
