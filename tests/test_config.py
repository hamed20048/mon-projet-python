"""
tests/test_config.py
=====================
Tests unitaires pour les modules de configuration.
Vérifier : python -m pytest tests/ -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from datetime import datetime, time


# ─────────────────────────────────────────────
# Tests cabinet_schedule
# ─────────────────────────────────────────────
class TestCabinetSchedule:
    def test_get_current_period_returns_dict(self):
        from config.cabinet_schedule import get_current_period
        result = get_current_period()
        assert isinstance(result, dict)
        assert "type" in result
        assert "description" in result

    def test_get_schedule_today_returns_schedule_or_none(self):
        from config.cabinet_schedule import get_schedule_today
        result = get_schedule_today()
        # Peut être None (dimanche/férié) ou un DaySchedule
        assert result is None or hasattr(result, "ouverture")

    def test_period_type_is_valid(self):
        from config.cabinet_schedule import get_current_period, PeriodType
        result = get_current_period()
        valid_types = [p.value for p in PeriodType]
        assert result["type"] in valid_types


# ─────────────────────────────────────────────
# Tests energy_tariffs
# ─────────────────────────────────────────────
class TestEnergyTariffs:
    def test_get_tarif_actuel_returns_dict(self):
        from config.energy_tariffs import get_tarif_actuel
        tarif = get_tarif_actuel()
        assert "cle" in tarif
        assert "prix" in tarif
        assert tarif["prix"] > 0

    def test_calcul_cout_horaire_at_100pct(self):
        from config.energy_tariffs import calcul_cout_horaire
        cout = calcul_cout_horaire(100)
        assert cout > 0

    def test_calcul_cout_horaire_at_0pct(self):
        from config.energy_tariffs import calcul_cout_horaire
        cout = calcul_cout_horaire(0)
        assert cout == 0.0

    def test_cout_50pct_is_half_of_100pct(self):
        from config.energy_tariffs import calcul_cout_horaire
        assert abs(calcul_cout_horaire(50) - calcul_cout_horaire(100) / 2) < 0.001


# ─────────────────────────────────────────────
# Tests zones_config
# ─────────────────────────────────────────────
class TestZonesConfig:
    def test_zones_not_empty(self):
        from config.zones_config import ZONES
        assert len(ZONES) > 0

    def test_salle_attente_has_highest_priority(self):
        from config.zones_config import ZONES
        assert "salle_attente" in ZONES
        sa_prio = ZONES["salle_attente"].priorite
        for zid, zone in ZONES.items():
            if zid != "salle_attente":
                assert sa_prio <= zone.priorite, \
                    "Salle d'attente doit avoir la priorité la plus haute (1)"

    def test_all_zones_have_temp_cible(self):
        from config.zones_config import ZONES
        for zone in ZONES.values():
            assert 16 <= zone.temp_cible <= 30, f"Temp cible hors plage pour {zone.id}"
