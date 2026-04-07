"""
tests/test_agent.py
====================
Tests unitaires pour la logique de l'agent :
decision_engine, evaluator, stop_guard, planner.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import config.settings as settings
settings.SIMULATION_MODE = True

import pytest


class TestDecisionEngine:
    def test_parse_valid_final_decision(self):
        from agent.decision_engine import parse_llm_decision
        text = """
Analyse terminée.

FINAL_DECISION:
{
  "decisions": [
    {
      "zone_id": "salle_attente",
      "puissance_pct": 70,
      "mode": "COOL",
      "justification": "Température 28°C avec 4 patients présents"
    }
  ],
  "resume": "Refroidissement actif salle d'attente",
  "score_confort": 0.85,
  "economie_activee": false,
  "prochain_evenement": "Pause déjeuner dans 45 min"
}"""
        decision = parse_llm_decision(text)
        assert decision.parsing_ok
        assert len(decision.decisions) == 1
        assert decision.decisions[0].zone_id == "salle_attente"
        assert decision.decisions[0].puissance_pct == 70
        assert decision.decisions[0].mode == "COOL"
        assert abs(decision.score_confort - 0.85) < 0.01

    def test_parse_missing_final_decision_returns_fallback(self):
        from agent.decision_engine import parse_llm_decision
        decision = parse_llm_decision("Texte sans FINAL_DECISION")
        assert not decision.parsing_ok
        assert len(decision.decisions) > 0   # fallback actif

    def test_eco_mode_caps_power_at_60(self):
        from agent.decision_engine import parse_llm_decision
        text = """FINAL_DECISION:
{
  "decisions": [{"zone_id": "salle_attente", "puissance_pct": 90, "mode": "ECO", "justification": "test"}],
  "resume": "test", "score_confort": 0.5, "economie_activee": true, "prochain_evenement": "rien"
}"""
        decision = parse_llm_decision(text)
        assert decision.decisions[0].puissance_pct <= 60

    def test_off_mode_forces_zero_power(self):
        from agent.decision_engine import parse_llm_decision
        text = """FINAL_DECISION:
{
  "decisions": [{"zone_id": "bureau", "puissance_pct": 50, "mode": "OFF", "justification": "test"}],
  "resume": "test", "score_confort": 0.5, "economie_activee": false, "prochain_evenement": "rien"
}"""
        decision = parse_llm_decision(text)
        assert decision.decisions[0].puissance_pct == 0

    def test_power_clamped_to_100(self):
        from agent.decision_engine import parse_llm_decision
        text = """FINAL_DECISION:
{
  "decisions": [{"zone_id": "salle_attente", "puissance_pct": 999, "mode": "COOL", "justification": "test"}],
  "resume": "test", "score_confort": 0.5, "economie_activee": false, "prochain_evenement": "rien"
}"""
        decision = parse_llm_decision(text)
        assert decision.decisions[0].puissance_pct <= 100


class TestStopGuard:
    def test_no_stop_at_start(self):
        from agent.stop_guard import StopGuard
        g = StopGuard()
        g.reset()
        stop, _ = g.should_stop()
        assert not stop

    def test_stop_after_max_iterations(self):
        from agent.stop_guard import StopGuard
        from config.settings import MAX_ITERATIONS
        g = StopGuard()
        g.reset()
        for _ in range(MAX_ITERATIONS):
            g.iteration()
        stop, raison = g.should_stop()
        assert stop
        assert "itérations" in raison.lower() or "iteration" in raison.lower()

    def test_fallback_after_multiple_errors(self):
        from agent.stop_guard import StopGuard
        g = StopGuard()
        g._max_errors = 2
        assert not g.fallback_actif
        g.register_error(Exception("err1"))
        assert not g.fallback_actif
        g.register_error(Exception("err2"))
        assert g.fallback_actif

    def test_success_resets_error_count(self):
        from agent.stop_guard import StopGuard
        g = StopGuard()
        g.register_error(Exception("test"))
        g.register_success()
        assert not g.fallback_actif


class TestEvaluator:
    def test_evaluate_returns_scores(self):
        from agent.evaluator import Evaluator
        from agent.decision_engine import parse_llm_decision

        text = """FINAL_DECISION:
{
  "decisions": [{"zone_id": "salle_attente", "puissance_pct": 60, "mode": "COOL", "justification": "ok"}],
  "resume": "test", "score_confort": 0.8, "economie_activee": false, "prochain_evenement": "rien"
}"""
        decision = parse_llm_decision(text)
        evaluator = Evaluator()
        temperatures  = [{"zone_id": "salle_attente", "temperature_c": 24.5}]
        presences     = [{"zone_id": "salle_attente", "personnes": 3}]
        energy        = {"tarif_actuel": {"cle": "heure_normale"}, "cout_heure_tnd": 0.1}

        rapport = evaluator.evaluate(decision, temperatures, presences, energy)
        assert "score_confort" in rapport
        assert "score_global" in rapport
        assert 0.0 <= rapport["score_confort"] <= 1.0
        assert 0.0 <= rapport["score_global"]   <= 1.0

    def test_perfect_temperature_gives_high_comfort(self):
        from agent.evaluator import Evaluator
        score = Evaluator._score_confort(24.0, 24.0)   # parfait
        assert score == 1.0

    def test_far_temperature_gives_low_comfort(self):
        from agent.evaluator import Evaluator
        score = Evaluator._score_confort(35.0, 24.0)   # 11° d'écart
        assert score < 0.3


class TestShortTermMemory:
    def test_add_and_retrieve(self):
        from memory.short_term import ShortTermMemory
        mem = ShortTermMemory()
        mem.add("user", "Bonjour")
        mem.add("assistant", "Analyse en cours")
        msgs = mem.get_messages_for_llm()
        assert len(msgs) == 2
        assert msgs[0]["role"] == "user"
        assert msgs[1]["role"] == "assistant"

    def test_clear_resets_memory(self):
        from memory.short_term import ShortTermMemory
        mem = ShortTermMemory()
        mem.add("user", "test")
        mem.clear()
        assert len(mem) == 0

    def test_trim_keeps_within_limit(self):
        from memory.short_term import ShortTermMemory, MAX_MESSAGES
        mem = ShortTermMemory()
        for i in range(MAX_MESSAGES + 10):
            mem.add("user" if i % 2 == 0 else "assistant", f"msg {i}")
        assert len(mem) <= MAX_MESSAGES


class TestOfflineFallback:
    def test_fallback_returns_decisions(self):
        from edge.offline_fallback import run_fallback_rules
        decision = run_fallback_rules()
        assert decision is not None
        assert len(decision.decisions) > 0

    def test_fallback_decisions_have_valid_power(self):
        from edge.offline_fallback import run_fallback_rules
        decision = run_fallback_rules()
        for zd in decision.decisions:
            assert 0 <= zd.puissance_pct <= 100
            assert zd.mode in ("COOL", "OFF", "ECO")


# ─────────────────────────────────────────────
# POINT D'ENTRÉE DIRECT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    import subprocess
    subprocess.run(["python", "-m", "pytest", __file__, "-v", "--tb=short"])
