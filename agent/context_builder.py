"""
agent/context_builder.py
=========================
Construit le message utilisateur envoyé au LLM à chaque cycle.
Synthèse de toutes les données disponibles en un prompt clair et structuré.
Intègre le plan d'anticipation du Planner et le résumé de consommation.
"""

from datetime import datetime
from memory.long_term import LongTermMemory


class ContextBuilder:
    def __init__(self, db: LongTermMemory):
        self._db = db

    def build_initial_message(
        self,
        plan_text:     str = "",
        conso_summary: str = "",
    ) -> str:
        """
        Message d'amorce envoyé au LLM au début de chaque cycle.
        Intègre le plan d'anticipation et le résumé de consommation.
        """
        now   = datetime.now()
        stats = self._db.get_stats_journalieres(jours=1)
        reco  = self._get_recent_decisions_summary()

        sections = [
            f"Nouvelle itération de décision — {now.strftime('%H:%M:%S')}",
            "",
            "## Mémoire contextuelle",
            f"- Décisions aujourd'hui        : {stats.get('nb_decisions', 0)}",
            f"- Coût cumulé aujourd'hui      : {stats.get('cout_total', 0.0):.3f} TND",
            f"- Score de confort moyen       : {(stats.get('confort_moy') or 0.0):.2f}/1.0",
            reco,
        ]

        if conso_summary:
            sections += ["", "## Économies réalisées", f"- {conso_summary}"]

        if plan_text:
            sections += ["", plan_text]

        sections += [
            "",
            "## Instruction",
            "Lance ton analyse complète maintenant.",
            "Commence par check_schedule, puis collecte toutes les données nécessaires,",
            "envoie ta commande control_clim, puis termine par FINAL_DECISION.",
        ]

        return "\n".join(sections)

    def _get_recent_decisions_summary(self) -> str:
        decisions = self._db.get_decisions_recentes(heures=2)
        if not decisions:
            return "- Aucune décision récente (premier cycle ou redémarrage)"
        derniere = decisions[0]
        return (
            f"- Dernière décision ({derniere.get('timestamp', '?')[:16]}) : "
            f"zone={derniere.get('zone_id', '?')} "
            f"mode={derniere.get('mode', '?')} "
            f"puissance={derniere.get('puissance_pct', '?')}%"
        )

    def build_tool_result_message(self, tool_name: str, result_json: str) -> list:
        """
        Formate le résultat d'un outil pour l'injecter dans l'historique
        au format attendu par l'API Anthropic (tool_result).
        """
        return [{"type": "tool_result", "content": result_json}]
