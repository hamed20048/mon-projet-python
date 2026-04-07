"""
dashboard/report_gen.py
========================
Génère les rapports mensuels et exports CSV pour le responsable.
Format texte structuré (compatible copier-coller dans Excel).
🔧 REMPLACER : ajouter génération PDF avec reportlab si souhaité.
"""

import csv
import io
import logging
from datetime import datetime
from memory.long_term import LongTermMemory
from memory.consumption_history import ConsumptionHistory

logger = logging.getLogger(__name__)


class ReportGenerator:
    def __init__(self, db: LongTermMemory):
        self._db      = db
        self._history = ConsumptionHistory(db)

    def generate_monthly_text(self) -> str:
        """Rapport mensuel en texte structuré."""
        mensuel = self._history.get_rapport_mensuel()
        anomalies = self._history.detect_anomalies()
        stats = self._db.get_stats_journalieres(jours=30)

        lignes = [
            "=" * 55,
            "  RAPPORT MENSUEL — AGENT CLIMATISATION CABINET",
            f"  Généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}",
            "=" * 55,
            "",
            "── ÉCONOMIES RÉALISÉES ──────────────────────────────",
            f"  Coût agent IA    : {mensuel.get('cout_agent_tnd', 0):.2f} TND",
            f"  Coût classique   : {mensuel.get('cout_classique_tnd', 0):.2f} TND",
            f"  Économie totale  : {mensuel.get('economie_tnd', 0):.2f} TND",
            f"  Économie %       : {mensuel.get('economie_pct', 0):.1f}%",
            "",
            "── CONFORT ──────────────────────────────────────────",
            f"  Score moyen      : {mensuel.get('score_confort_moy', 0):.2f}/1.0",
            f"  Décisions prises : {stats.get('nb_decisions', 0)}",
            "",
        ]

        if anomalies:
            lignes += [
                "── ANOMALIES DÉTECTÉES ──────────────────────────────",
            ]
            for a in anomalies:
                lignes.append(f"  ⚠️  {a['message']}")
            lignes.append("")

        lignes += [
            "── RECOMMANDATIONS ──────────────────────────────────",
            "  • Vérifier les capteurs si anomalies détectées",
            "  • Ajuster les horaires si le cabinet change ses heures",
            "  • L'agent apprend : performances s'améliorent avec le temps",
            "=" * 55,
        ]

        return "\n".join(lignes)

    def export_decisions_csv(self, heures: int = 24 * 7) -> str:
        """Export CSV des décisions pour analyse dans Excel."""
        decisions = self._db.get_decisions_recentes(heures=heures)
        output    = io.StringIO()
        writer    = csv.DictWriter(
            output,
            fieldnames=["timestamp", "zone_id", "puissance_pct", "mode",
                        "temp_avant", "presence", "tarif", "cout_tnd",
                        "score_confort", "justification"],
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(decisions)
        return output.getvalue()

    def export_consumption_csv(self, jours: int = 30) -> str:
        """Export CSV de la consommation par heure."""
        data   = self._db.get_consommation_par_heure(jours=jours)
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=["heure", "conso_moy", "nb"],
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(data)
        return output.getvalue()
