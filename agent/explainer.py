"""
agent/explainer.py
==================
Génère des explications lisibles des décisions pour le dashboard
et les logs. Traduit les données techniques en langage naturel.
"""

from datetime import datetime
from agent.decision_engine import AgentDecision
from config.zones_config import ZONES


class Explainer:
    def format_decision_log(self, decision: AgentDecision) -> str:
        """Formate la décision pour les logs et le dashboard."""
        lines = [
            f"━━━ DÉCISION {datetime.now().strftime('%H:%M:%S')} ━━━",
            f"Résumé : {decision.resume}",
            f"Score confort : {decision.score_confort:.2f}/1.0",
            f"Économie active : {'OUI' if decision.economie_activee else 'NON'}",
            f"Prochain événement : {decision.prochain_evenement}",
            "",
        ]
        for zd in decision.decisions:
            nom = ZONES[zd.zone_id].nom if zd.zone_id in ZONES else zd.zone_id
            lines.append(
                f"  [{nom}] → {zd.mode} {zd.puissance_pct}% | {zd.justification}"
            )
        return "\n".join(lines)

    def build_dashboard_state(self, decision: AgentDecision, eval_report: dict,
                               temperatures: list[dict], presence: list[dict],
                               energy: dict) -> dict:
        """Construit l'état complet pour le dashboard web."""
        zones_state = {}
        temp_map     = {z["zone_id"]: z for z in temperatures}
        pres_map     = {z["zone_id"]: z for z in presence}

        for zd in decision.decisions:
            zid = zd.zone_id
            zones_state[zid] = {
                "nom":            ZONES[zid].nom if zid in ZONES else zid,
                "mode":           zd.mode,
                "puissance_pct":  zd.puissance_pct,
                "justification":  zd.justification,
                "temperature":    temp_map.get(zid, {}).get("temperature_c"),
                "humidite":       temp_map.get(zid, {}).get("humidite_pct"),
                "personnes":      pres_map.get(zid, {}).get("personnes", 0),
            }

        return {
            "timestamp":          datetime.now().isoformat(),
            "resume":             decision.resume,
            "score_confort":      eval_report.get("score_confort", 0),
            "score_global":       eval_report.get("score_global", 0),
            "cout_heure_tnd":     energy.get("cout_heure_tnd", 0),
            "consommation_kw":    energy.get("consommation_kw", 0),
            "tarif_actuel":       energy.get("tarif_actuel", {}),
            "economie_activee":   decision.economie_activee,
            "prochain_evenement": decision.prochain_evenement,
            "zones":              zones_state,
        }
