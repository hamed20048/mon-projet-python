"""
agent/agent_loop.py
====================
LA boucle agentique principale — le cœur du système.
Cycle : Observer → Analyser → Décider → Agir → Apprendre.

Gère :
  - L'appel au LLM avec les bons outils
  - L'exécution des tool_use retournés par le LLM
  - L'injection des résultats dans l'historique
  - La détection du FINAL_DECISION
  - Le fallback si le LLM est inaccessible
  - L'enregistrement en mémoire long terme
"""

import json
import logging
import time
from datetime import datetime, date

import anthropic

from config.settings          import ANTHROPIC_API_KEY, LLM_MODEL, LLM_MAX_TOKENS
from agent.system_prompt      import build_system_prompt
from agent.context_builder    import ContextBuilder
from agent.decision_engine    import parse_llm_decision, AgentDecision
from agent.evaluator          import Evaluator
from agent.explainer          import Explainer
from agent.stop_guard         import StopGuard
from agent.planner            import Planner
from memory.short_term        import ShortTermMemory
from memory.long_term         import LongTermMemory
from memory.pattern_learner   import PatternLearner
from memory.consumption_history import ConsumptionHistory
from tools.tool_registry      import ALL_TOOL_SCHEMAS, execute_tool
from tools.clim_controller    import control_clim, get_clim_state
from tools.temp_sensor        import read_temperatures
from tools.presence_detector  import detect_presence
from tools.energy_monitor     import get_energy
from tools.manual_override    import check_manual_override
from tools.alert_system       import check_alerts
from tools.weather_fetcher    import get_weather
from edge.offline_fallback    import run_fallback_rules
from dashboard.notifier       import get_notifier

logger = logging.getLogger(__name__)


class AgentLoop:
    def __init__(self, db: LongTermMemory, ui_state_ref: dict,
                 watchdog_heartbeat_cb=None):
        self._db                    = db
        self._ui_state              = ui_state_ref
        self._watchdog_heartbeat_cb = watchdog_heartbeat_cb
        self._client                = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        self._memory                = ShortTermMemory()
        self._learner               = PatternLearner(db)
        self._planner               = Planner(db)
        self._conso_history         = ConsumptionHistory(db)
        self._ctx                   = ContextBuilder(db)
        self._evaluator             = Evaluator()
        self._explainer             = Explainer()
        self._guard                 = StopGuard()
        self._notifier              = get_notifier()
        self._cycle_count           = 0
        self._last_daily_report_day = None

    # ─────────────────────────────────────────────────────────────────
    # POINT D'ENTRÉE : un cycle complet de décision
    # ─────────────────────────────────────────────────────────────────
    def run_one_cycle(self) -> dict:
        """
        Exécute un cycle complet de décision.
        Retourne un rapport de cycle.
        """
        self._cycle_count += 1
        self._guard.reset()
        self._memory.clear()

        logger.info(f"━━━ CYCLE #{self._cycle_count} — {datetime.now().strftime('%H:%M:%S')} ━━━")

        # ── Vérification override manuel AVANT tout ──────────────────
        override = check_manual_override()
        if override.get("override_actif"):
            logger.info(f"Override manuel actif — agent en pause ({override.get('reste_min')}min restantes)")
            return {"statut": "override_manuel", "reste_min": override.get("reste_min")}

        # ── Fallback mode si LLM inaccessible ───────────────────────
        if self._guard.fallback_actif:
            return self._run_fallback_cycle()

        try:
            rapport = self._run_llm_cycle()
            self._guard.register_success()
            # ── Heartbeat watchdog ───────────────────────────────────
            if self._watchdog_heartbeat_cb:
                self._watchdog_heartbeat_cb()
            # ── Rapport quotidien (une fois par jour à 18h30) ────────
            self._maybe_send_daily_report()
            return rapport
        except Exception as e:
            if self._guard.register_error(e):
                logger.critical("Basculement en mode fallback")
                self._notifier.send_alert("CRITIQUE", f"Agent en mode fallback : {e}")
            return {"statut": "erreur", "message": str(e)}

    # ─────────────────────────────────────────────────────────────────
    # CYCLE LLM COMPLET
    # ─────────────────────────────────────────────────────────────────
    def _run_llm_cycle(self) -> dict:
        # Récupérer la recommandation du pattern learner
        pattern_reco = self._learner.get_recommendation()

        # Construire le system prompt enrichi des patterns appris
        system = build_system_prompt(pattern_reco if pattern_reco.get("disponible") else None)

        # ── Collecter données rapides pour le Planner ────────────────
        try:
            _temps_quick    = read_temperatures().get("zones", [])
            _weather_quick  = get_weather()
            _temp_moy       = (
                sum(z.get("temperature_c", 25) for z in _temps_quick) / len(_temps_quick)
                if _temps_quick else 25.0
            )
            _temp_ext       = _weather_quick.get("temperature_ext_c", 28.0)
            _pres_quick     = detect_presence().get("total_personnes", 0)
            plan            = self._planner.build_plan(_temp_moy, _temp_ext, _pres_quick)
            plan_text       = self._planner.to_prompt_text(plan)
            conso_summary   = self._conso_history.get_summary_for_prompt()
        except Exception as e:
            logger.warning(f"Planner/conso pré-collecte échoué (non bloquant) : {e}")
            plan_text     = ""
            conso_summary = ""

        # Premier message : amorçage du cycle avec le plan intégré
        first_msg = self._ctx.build_initial_message(
            plan_text=plan_text,
            conso_summary=conso_summary
        )
        self._memory.add("user", first_msg)

        decision_finale: AgentDecision | None = None
        last_llm_text = ""

        # ── BOUCLE INTERNE : LLM → Outils → LLM … → FINAL_DECISION ──
        while True:
            stop, raison = self._guard.should_stop()
            if stop:
                logger.warning(f"Stop guard déclenché : {raison}")
                break

            self._guard.iteration()
            logger.debug(f"  Itération LLM #{self._guard.iteration_count}")

            # Appel LLM
            response = self._client.messages.create(
                model     = LLM_MODEL,
                max_tokens= LLM_MAX_TOKENS,
                system    = system,
                tools     = ALL_TOOL_SCHEMAS,
                messages  = self._memory.get_messages_for_llm(),
            )

            # ── Traitement de la réponse ─────────────────────────────
            assistant_content = response.content
            self._memory.add("assistant", assistant_content)

            # Extraire le texte de la réponse
            llm_text = self._extract_text(assistant_content)
            last_llm_text = llm_text

            # Détecter FINAL_DECISION
            if "FINAL_DECISION:" in llm_text:
                decision_finale = parse_llm_decision(llm_text)
                logger.info(f"FINAL_DECISION reçu — parsing_ok={decision_finale.parsing_ok}")
                break

            # Fin naturelle sans tool_use ni FINAL_DECISION
            if response.stop_reason == "end_turn":
                logger.warning("LLM a fini sans FINAL_DECISION — forçage parse")
                decision_finale = parse_llm_decision(llm_text)
                break

            # ── Exécution des tool_use ───────────────────────────────
            if response.stop_reason == "tool_use":
                tool_results = self._execute_tool_blocks(assistant_content)
                # Injecter les résultats comme message "user"
                self._memory.add("user", tool_results)

        # ── POST-CYCLE : Appliquer + Évaluer + Persister ─────────────
        if decision_finale is None:
            decision_finale = parse_llm_decision(last_llm_text)

        rapport = self._post_cycle(decision_finale)
        return rapport

    # ─────────────────────────────────────────────────────────────────
    # EXÉCUTION DES OUTILS
    # ─────────────────────────────────────────────────────────────────
    def _execute_tool_blocks(self, content_blocks: list) -> list:
        """
        Exécute tous les blocs tool_use et retourne les tool_result
        au format attendu par l'API Anthropic.
        """
        results = []
        for block in content_blocks:
            if not hasattr(block, "type") or block.type != "tool_use":
                continue

            tool_name  = block.name
            tool_input = block.input if hasattr(block, "input") else {}
            tool_id    = block.id    if hasattr(block, "id")    else "unknown"

            logger.debug(f"    Outil : {tool_name}({json.dumps(tool_input, ensure_ascii=False)[:80]})")

            result_json = execute_tool(tool_name, tool_input)

            results.append({
                "type":       "tool_result",
                "tool_use_id": tool_id,
                "content":    result_json,
            })

        return results

    # ─────────────────────────────────────────────────────────────────
    # POST-CYCLE : Évaluation + Persistence + Dashboard
    # ─────────────────────────────────────────────────────────────────
    def _post_cycle(self, decision: AgentDecision) -> dict:
        # Appliquer les commandes (au cas où le LLM n'a pas appelé control_clim)
        self._apply_decisions(decision)

        # Collecter données pour évaluation
        temp_data     = read_temperatures().get("zones", [])
        presence_data = detect_presence().get("zones", [])
        energy_data   = get_energy()

        # Évaluer la qualité de la décision
        eval_report = self._evaluator.evaluate(
            decision, temp_data, presence_data, energy_data
        )

        # Persister en mémoire long terme
        self._persist(decision, temp_data, presence_data, energy_data, eval_report)

        # Mettre à jour l'état du dashboard
        self._ui_state.update(
            self._explainer.build_dashboard_state(
                decision, eval_report, temp_data, presence_data, energy_data
            )
        )

        # Vérifier et envoyer les alertes critiques
        self._check_and_send_alerts(temp_data)

        # Log lisible
        logger.info(self._explainer.format_decision_log(decision))

        return {
            "statut":         "ok",
            "cycle":          self._cycle_count,
            "score_global":   eval_report.get("score_global", 0),
            "cout_tnd":       energy_data.get("cout_heure_tnd", 0),
            "parsing_ok":     decision.parsing_ok,
            "timestamp":      datetime.now().isoformat(),
        }

    def _apply_decisions(self, decision: AgentDecision):
        """
        Applique les commandes si le LLM ne les a pas déjà envoyées via tool_use.
        Double sécurité.
        """
        etat_actuel = get_clim_state().get("etats", {})
        for zd in decision.decisions:
            actuel = etat_actuel.get(zd.zone_id, {})
            # Éviter d'envoyer la même commande inutilement
            if (actuel.get("puissance_pct") != zd.puissance_pct or
                    actuel.get("mode") != zd.mode):
                control_clim(zd.zone_id, zd.puissance_pct, zd.mode)

    def _persist(self, decision: AgentDecision, temps: list, presences: list,
                 energy: dict, eval_report: dict):
        temp_map = {z["zone_id"]: z for z in temps}
        pres_map = {z["zone_id"]: z for z in presences}
        tarif    = energy.get("tarif_actuel", {}).get("cle", "?")
        cout     = energy.get("cout_heure_tnd", 0.0)

        for zd in decision.decisions:
            self._db.save_decision(
                zone_id       = zd.zone_id,
                puissance_pct = zd.puissance_pct,
                mode          = zd.mode,
                periode       = decision.prochain_evenement,
                temp_avant    = temp_map.get(zd.zone_id, {}).get("temperature_c", 0),
                presence      = pres_map.get(zd.zone_id, {}).get("personnes", 0),
                tarif         = tarif,
                cout_tnd      = cout,
                justification = zd.justification,
                score_confort = eval_report.get("score_confort", 0),
            )

        for zd in temps:
            self._db.save_mesure(
                zone_id       = zd.get("zone_id", "?"),
                temperature   = zd.get("temperature_c", 0),
                humidite      = zd.get("humidite_pct", 0),
                presence      = pres_map.get(zd.get("zone_id"), {}).get("personnes", 0),
                consommation_kw = energy.get("consommation_kw", 0),
                temp_ext      = 0,   # complété par weather si disponible
            )

    # ─────────────────────────────────────────────────────────────────
    # MODE FALLBACK (LLM inaccessible)
    # ─────────────────────────────────────────────────────────────────
    def _run_fallback_cycle(self) -> dict:
        logger.warning("Mode FALLBACK — règles fixes actives")
        decision = run_fallback_rules()
        self._apply_decisions(decision)
        return {"statut": "fallback", "cycle": self._cycle_count,
                "resume": decision.resume}

    # ─────────────────────────────────────────────────────────────────
    # UTILITAIRES
    # ─────────────────────────────────────────────────────────────────
    @staticmethod
    def _extract_text(content_blocks) -> str:
        """Extrait le texte brut des content blocks Anthropic."""
        if isinstance(content_blocks, str):
            return content_blocks
        parts = []
        for block in (content_blocks if isinstance(content_blocks, list) else []):
            if hasattr(block, "type"):
                if block.type == "text":
                    parts.append(block.text)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "\n".join(parts)

    def trigger_learning(self):
        """Lance l'apprentissage des patterns (appeler périodiquement)."""
        logger.info("Déclenchement apprentissage patterns...")
        result = self._learner.learn_from_history()
        logger.info(f"Apprentissage terminé : {result}")
        return result

    def _maybe_send_daily_report(self):
        """
        Envoie le rapport quotidien une seule fois par jour à 18h30
        (heure de fermeture habituelle du cabinet).
        """
        now = datetime.now()
        if now.hour == 18 and now.minute >= 30:
            today = date.today()
            if self._last_daily_report_day != today:
                try:
                    rapport = self._conso_history.get_rapport_journalier()
                    self._notifier.send_daily_summary(rapport)
                    self._last_daily_report_day = today
                    logger.info("Rapport quotidien envoyé")
                except Exception as e:
                    logger.warning(f"Erreur envoi rapport quotidien : {e}")

    def _check_and_send_alerts(self, temp_data: list):
        """Vérifie les alertes et les envoie si critique."""
        try:
            alertes = check_alerts(temperatures=temp_data)
            for alerte in alertes.get("alertes", []):
                if alerte.get("niveau") == "CRITIQUE":
                    self._notifier.send_alert(
                        niveau  = alerte["niveau"],
                        message = alerte["message"],
                        zone    = alerte.get("zone_id", ""),
                    )
        except Exception as e:
            logger.warning(f"Erreur vérification alertes : {e}")
