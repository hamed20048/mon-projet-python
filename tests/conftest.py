"""
tests/conftest.py
==================
Configuration globale de pytest.
Fixtures partagées entre tous les fichiers de test.
Active automatiquement le mode simulation avant chaque test.
"""

import sys
import os
import pytest

# Ajouter la racine du projet au PYTHONPATH
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


# ─────────────────────────────────────────────
# FIXTURES GLOBALES
# ─────────────────────────────────────────────

@pytest.fixture(autouse=True)
def force_simulation_mode():
    """
    Force le mode simulation pour tous les tests.
    Évite toute lecture GPIO ou appel réseau réel.
    """
    import config.settings as settings
    original = settings.SIMULATION_MODE
    settings.SIMULATION_MODE = True
    yield
    settings.SIMULATION_MODE = original


@pytest.fixture
def tmp_db(tmp_path):
    """
    Base de données SQLite temporaire pour les tests de mémoire.
    Supprimée automatiquement après chaque test.
    """
    import config.settings as settings
    original_path = settings.DB_PATH
    settings.DB_PATH = tmp_path / "test_memory.db"

    from memory.long_term import LongTermMemory
    db = LongTermMemory()
    yield db

    settings.DB_PATH = original_path


@pytest.fixture
def sample_temperatures():
    """Données de température typiques pour les tests."""
    return [
        {"zone_id": "salle_attente",  "temperature_c": 26.5, "humidite_pct": 55, "statut": "ok"},
        {"zone_id": "consultation_1", "temperature_c": 24.0, "humidite_pct": 50, "statut": "ok"},
        {"zone_id": "bureau",         "temperature_c": 25.0, "humidite_pct": 52, "statut": "ok"},
    ]


@pytest.fixture
def sample_presences():
    """Données de présence typiques pour les tests."""
    return [
        {"zone_id": "salle_attente",  "personnes": 4, "occupe": True},
        {"zone_id": "consultation_1", "personnes": 1, "occupe": True},
        {"zone_id": "bureau",         "personnes": 1, "occupe": True},
    ]


@pytest.fixture
def sample_energy():
    """Données d'énergie typiques pour les tests."""
    return {
        "consommation_kw":  1.8,
        "cout_heure_tnd":   0.279,
        "tarif_actuel":     {"cle": "heure_normale", "nom": "Heure normale", "prix": 0.155},
        "puissance_moy_pct": 72,
        "nb_zones_actives":  3,
    }


@pytest.fixture
def sample_decision_text():
    """Texte LLM complet avec FINAL_DECISION valide."""
    return """
Analyse de la situation :
- Salle d'attente : 26.5°C avec 4 patients — refroidissement nécessaire
- Consultation : 24°C, médecin présent — maintenir
- Bureau : 25°C, 1 secrétaire — mode économique

FINAL_DECISION:
{
  "decisions": [
    {
      "zone_id": "salle_attente",
      "puissance_pct": 80,
      "mode": "COOL",
      "justification": "26.5°C trop chaud, 4 patients présents"
    },
    {
      "zone_id": "consultation_1",
      "puissance_pct": 50,
      "mode": "COOL",
      "justification": "Température confortable, médecin en consultation"
    },
    {
      "zone_id": "bureau",
      "puissance_pct": 30,
      "mode": "ECO",
      "justification": "1 personne, tarif normal — économiser"
    }
  ],
  "resume": "Refroidissement prioritaire salle d'attente, maintien consultation, ECO bureau",
  "score_confort": 0.85,
  "economie_activee": false,
  "prochain_evenement": "Pause déjeuner dans 45 minutes"
}"""


@pytest.fixture
def mock_anthropic(monkeypatch):
    """
    Mock du client Anthropic pour les tests qui ne doivent pas appeler l'API.
    Retourne une réponse FINAL_DECISION simulée.
    """
    import unittest.mock as mock

    class FakeContent:
        type = "text"
        text = """
Analyse simulation test.

FINAL_DECISION:
{
  "decisions": [
    {"zone_id": "salle_attente", "puissance_pct": 60, "mode": "COOL", "justification": "Test simulation"},
    {"zone_id": "consultation_1", "puissance_pct": 40, "mode": "COOL", "justification": "Test simulation"},
    {"zone_id": "bureau", "puissance_pct": 20, "mode": "ECO", "justification": "Test simulation"}
  ],
  "resume": "Cycle test simulation",
  "score_confort": 0.75,
  "economie_activee": false,
  "prochain_evenement": "Prochain cycle dans 60s"
}"""

    class FakeResponse:
        content     = [FakeContent()]
        stop_reason = "end_turn"

    fake_client = mock.MagicMock()
    fake_client.messages.create.return_value = FakeResponse()

    monkeypatch.setattr("anthropic.Anthropic", lambda **kw: fake_client)
    return fake_client
