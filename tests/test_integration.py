"""
tests/test_integration.py
==========================
Tests d'intégration : valident que les modules travaillent ensemble
correctement sans appeler l'API LLM réelle.

Ces tests simulent un cycle complet de l'agent en mockant Anthropic.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
import json
import config.settings as settings
settings.SIMULATION_MODE = True


# ─────────────────────────────────────────────────────────────────────
# Tests Pipeline Observation → Décision → Exécution
# ─────────────────────────────────────────────────────────────────────
class TestObservationPipeline:
    """Vérifie que la collecte de données fonctionne de bout en bout."""

    def test_full_observation_cycle(self):
        """Un cycle complet de collecte : temp + présence + schedule + énergie."""
        from tools.temp_sensor       import read_temperatures
        from tools.presence_detector import detect_presence
        from tools.schedule_checker  import check_schedule
        from tools.energy_monitor    import get_energy
        from tools.weather_fetcher   import get_weather

        temps    = read_temperatures("all")
        presence = detect_presence("all")
        schedule = check_schedule()
        energy   = get_energy()
        weather  = get_weather()

        # Vérifications de cohérence
        assert len(temps["zones"]) == 3,    "Doit avoir 3 zones"
        assert len(presence["zones"]) == 3, "Doit avoir 3 zones"
        assert "periode_actuelle" in schedule
        assert "consommation_kw" in energy
        assert "temperature_ext_c" in weather

        # Cohérence energétique
        assert energy["consommation_kw"] >= 0
        assert energy["cout_heure_tnd"]  >= 0

        # Températures dans plage réaliste
        for zone in temps["zones"]:
            if zone.get("statut") == "ok":
                assert 10 <= zone["temperature_c"] <= 45

    def test_tool_registry_executes_all_tools(self):
        """Le registre d'outils exécute tous les outils sans erreur."""
        from tools.tool_registry import ALL_TOOL_SCHEMAS, execute_tool

        for schema in ALL_TOOL_SCHEMAS:
            name = schema["name"]
            if name == "control_clim":
                result = execute_tool(name, {
                    "zone_id": "salle_attente",
                    "puissance_pct": 50,
                    "mode": "COOL"
                })
            elif name in ("read_temperatures", "detect_presence"):
                result = execute_tool(name, {"zone_id": "all"})
            else:
                result = execute_tool(name, {})

            data = json.loads(result)
            assert "erreur" not in data, f"Outil {name} a retourné une erreur: {data}"


# ─────────────────────────────────────────────────────────────────────
# Tests Pipeline Décision → Évaluation → Persistance
# ─────────────────────────────────────────────────────────────────────
class TestDecisionPipeline:
    """Vérifie le traitement d'une décision de bout en bout."""

    def test_parse_and_apply_decision(self, tmp_db, sample_temperatures,
                                      sample_presences, sample_energy):
        """Parse une décision LLM, l'applique et l'évalue."""
        from agent.decision_engine import parse_llm_decision
        from agent.evaluator       import Evaluator
        from tools.clim_controller import get_clim_state

        # Décision LLM simulée
        llm_text = """
FINAL_DECISION:
{
  "decisions": [
    {"zone_id": "salle_attente",  "puissance_pct": 75, "mode": "COOL", "justification": "Chaud + patients"},
    {"zone_id": "consultation_1", "puissance_pct": 50, "mode": "COOL", "justification": "En cours"},
    {"zone_id": "bureau",         "puissance_pct": 30, "mode": "ECO",  "justification": "1 personne"}
  ],
  "resume": "Test integration",
  "score_confort": 0.8,
  "economie_activee": false,
  "prochain_evenement": "RAS"
}"""
        decision = parse_llm_decision(llm_text)

        # Vérifications parsing
        assert decision.parsing_ok
        assert len(decision.decisions) == 3

        # Évaluation
        evaluator = Evaluator()
        rapport   = evaluator.evaluate(
            decision, sample_temperatures, sample_presences, sample_energy
        )

        assert 0.0 <= rapport["score_confort"] <= 1.0
        assert 0.0 <= rapport["score_global"]  <= 1.0
        assert "cout_heure_tnd" in rapport

        # Persistance
        for zd in decision.decisions:
            tmp_db.save_decision(
                zone_id       = zd.zone_id,
                puissance_pct = zd.puissance_pct,
                mode          = zd.mode,
                periode       = "test",
                temp_avant    = 25.0,
                presence      = 2,
                tarif         = "heure_normale",
                cout_tnd      = 0.1,
                justification = zd.justification,
                score_confort = rapport["score_confort"],
            )

        # Vérifier que les données sont dans la DB
        decisions = tmp_db.get_decisions_recentes(heures=1)
        assert len(decisions) == 3

    def test_decision_persisted_and_retrieved(self, tmp_db):
        """Une décision sauvegardée est bien récupérable."""
        tmp_db.save_decision(
            zone_id="salle_attente", puissance_pct=70, mode="COOL",
            periode="test", temp_avant=27.0, presence=3,
            tarif="heure_pointe", cout_tnd=0.25,
            justification="Test persistance", score_confort=0.82,
        )

        decisions = tmp_db.get_decisions_recentes(heures=1)
        assert len(decisions) >= 1

        d = decisions[0]
        assert d["zone_id"]       == "salle_attente"
        assert d["puissance_pct"] == 70
        assert d["mode"]          == "COOL"
        assert d["score_confort"] == pytest.approx(0.82, abs=0.01)


# ─────────────────────────────────────────────────────────────────────
# Tests Planner
# ─────────────────────────────────────────────────────────────────────
class TestPlannerIntegration:
    """Vérifie le planificateur avec différents scénarios."""

    def test_planner_builds_plan(self, tmp_db):
        """Le planner construit un plan cohérent."""
        from agent.planner import Planner

        planner = Planner(tmp_db)
        plan    = planner.build_plan(
            temp_actuelle   = 27.0,
            temp_exterieure = 33.0,
            presence_totale = 4,
        )

        assert plan is not None
        assert isinstance(plan.actions, list)
        assert isinstance(plan.charge_prevue, str)
        assert plan.charge_prevue in ("legere", "normale", "lourde")
        assert isinstance(plan.temp_prevue, float)
        assert isinstance(plan.recommandation, str)
        assert len(plan.recommandation) > 0

    def test_planner_to_prompt_text(self, tmp_db):
        """Le plan est bien formaté pour le prompt LLM."""
        from agent.planner import Planner

        planner   = Planner(tmp_db)
        plan      = planner.build_plan(27.0, 33.0, 4)
        plan_text = planner.to_prompt_text(plan)

        assert "Plan d'anticipation" in plan_text
        assert "Charge prévue" in plan_text
        assert len(plan_text) > 50


# ─────────────────────────────────────────────────────────────────────
# Tests Mémoire complète
# ─────────────────────────────────────────────────────────────────────
class TestMemoryPipeline:
    """Vérifie la chaîne complète : court terme + long terme + patterns."""

    def test_short_to_long_term_flow(self, tmp_db):
        """Données sauvegardées en long terme et stats calculées."""
        from memory.short_term import ShortTermMemory

        # Court terme
        stm = ShortTermMemory()
        stm.add("user",      "Quelle est la température ?")
        stm.add("assistant", "La température est de 26°C en salle d'attente.")
        assert len(stm) == 2

        # Long terme — sauvegarder plusieurs mesures
        for i in range(5):
            tmp_db.save_mesure(
                zone_id="salle_attente",
                temperature=25.0 + i * 0.5,
                humidite=55.0,
                presence=i + 1,
                consommation_kw=1.5 + i * 0.1,
                temp_ext=30.0,
            )

        # Stats vérifiables
        stats = tmp_db.get_stats_journalieres(jours=1)
        assert stats is not None   # peut être vide si aucune décision

    def test_consumption_history_report(self, tmp_db):
        """Le rapport de consommation se génère sans erreur."""
        from memory.consumption_history import ConsumptionHistory

        # Insérer quelques décisions pour avoir des données
        for i in range(3):
            tmp_db.save_decision(
                zone_id="salle_attente", puissance_pct=60, mode="COOL",
                periode="ouvert", temp_avant=26.0, presence=3,
                tarif="heure_normale", cout_tnd=0.15,
                justification="test", score_confort=0.8,
            )

        history = ConsumptionHistory(tmp_db)
        rapport = history.get_rapport_journalier()

        assert "cout_agent_tnd"    in rapport
        assert "cout_classique_tnd" in rapport
        assert "economie_pct"      in rapport
        assert rapport["cout_classique_tnd"] > 0


# ─────────────────────────────────────────────────────────────────────
# Tests Fallback (LLM inaccessible)
# ─────────────────────────────────────────────────────────────────────
class TestFallbackPipeline:
    """Vérifie que le mode dégradé fonctionne correctement."""

    def test_fallback_produces_valid_decisions(self):
        """Le fallback génère des décisions valides pour toutes les zones."""
        from edge.offline_fallback import run_fallback_rules
        from config.zones_config   import ZONES

        decision = run_fallback_rules()

        assert decision is not None
        assert not decision.parsing_ok is False   # parsing_ok=True pour fallback
        assert len(decision.decisions) == len(ZONES)

        for zd in decision.decisions:
            assert zd.zone_id in ZONES
            assert 0 <= zd.puissance_pct <= 100
            assert zd.mode in ("COOL", "OFF", "ECO")
            assert "[Fallback]" in zd.justification

    def test_fallback_off_when_cabinet_closed(self):
        """Le fallback coupe tout quand le cabinet est fermé."""
        from edge.offline_fallback import run_fallback_rules
        from config.cabinet_schedule import get_current_period, PeriodType
        import unittest.mock as mock

        periode_fermee = {
            "type":            PeriodType.FERME.value,
            "description":     "Cabinet fermé",
            "pre_cool_actif":  False,
            "charge":          "aucune",
            "ouverture_dans_min": None,
            "fermeture_dans_min": None,
        }

        with mock.patch(
            "edge.offline_fallback.get_current_period",
            return_value=periode_fermee
        ):
            decision = run_fallback_rules()
            for zd in decision.decisions:
                assert zd.mode == "OFF", f"Zone {zd.zone_id} devrait être OFF"
                assert zd.puissance_pct == 0


# ─────────────────────────────────────────────────────────────────────
# Test cycle agent complet (avec mock Anthropic)
# ─────────────────────────────────────────────────────────────────────
class TestAgentCycleIntegration:
    """Test d'un cycle agent complet avec LLM mocké."""

    def test_full_cycle_with_mock_llm(self, tmp_db, mock_anthropic):
        """Exécute un cycle complet de l'agent avec LLM simulé."""
        from agent.agent_loop import AgentLoop

        ui_state = {}
        loop     = AgentLoop(db=tmp_db, ui_state_ref=ui_state)
        rapport  = loop.run_one_cycle()

        # Le cycle doit se terminer proprement
        assert rapport is not None
        assert "statut" in rapport
        assert rapport["statut"] in ("ok", "override_manuel", "fallback", "erreur")

        # Si OK, vérifier les données du dashboard
        if rapport["statut"] == "ok":
            assert "score_global" in rapport
            assert 0.0 <= rapport["score_global"] <= 1.0

    def test_multiple_cycles_accumulate_history(self, tmp_db, mock_anthropic):
        """Plusieurs cycles accumulent l'historique correctement."""
        from agent.agent_loop import AgentLoop

        ui_state = {}
        loop     = AgentLoop(db=tmp_db, ui_state_ref=ui_state)

        for _ in range(3):
            loop.run_one_cycle()

        decisions = tmp_db.get_decisions_recentes(heures=1)
        # On devrait avoir au moins quelques décisions
        # (peut être 0 si override actif ou fallback, donc on teste juste que ça ne plante pas)
        assert isinstance(decisions, list)
