"""
tests/test_tools.py
====================
Tests unitaires pour tous les outils de l'agent.
Ces tests fonctionnent en mode simulation (SIMULATION_MODE=True).
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import config.settings as settings
settings.SIMULATION_MODE = True   # toujours simulation pour les tests

import pytest
from datetime import datetime


class TestTempSensor:
    def test_read_all_zones_returns_data(self):
        from tools.temp_sensor import read_temperatures
        result = read_temperatures("all")
        assert "zones" in result
        assert len(result["zones"]) > 0

    def test_temperature_in_realistic_range(self):
        from tools.temp_sensor import read_temperatures
        result = read_temperatures("all")
        for zone in result["zones"]:
            if zone.get("statut") == "ok":
                t = zone["temperature_c"]
                assert 10 <= t <= 45, f"Température irréaliste : {t}°C"

    def test_specific_zone(self):
        from tools.temp_sensor import read_temperatures
        from config.zones_config import ZONES
        first_zone = list(ZONES.keys())[0]
        result = read_temperatures(first_zone)
        assert "zones" in result
        assert len(result["zones"]) == 1
        assert result["zones"][0]["zone_id"] == first_zone

    def test_unknown_zone_returns_error(self):
        from tools.temp_sensor import read_temperatures
        result = read_temperatures("zone_inconnue_xyz")
        assert "erreur" in result


class TestPresenceDetector:
    def test_detect_all_zones(self):
        from tools.presence_detector import detect_presence
        result = detect_presence("all")
        assert "zones" in result
        assert "total_personnes" in result
        assert result["total_personnes"] >= 0

    def test_personnes_count_non_negative(self):
        from tools.presence_detector import detect_presence
        result = detect_presence("all")
        for zone in result["zones"]:
            assert zone.get("personnes", 0) >= 0


class TestClimController:
    def test_control_cool_mode(self):
        from tools.clim_controller import control_clim
        result = control_clim("salle_attente", 60, "COOL")
        assert "commandes" in result
        cmd = result["commandes"][0]
        assert cmd["statut"] == "ok"
        assert cmd["puissance_pct"] == 60

    def test_control_off_forces_zero_power(self):
        from tools.clim_controller import control_clim
        result = control_clim("salle_attente", 80, "OFF")
        cmd = result["commandes"][0]
        assert cmd["puissance_pct"] == 0

    def test_eco_caps_at_60pct(self):
        from tools.clim_controller import control_clim
        result = control_clim("salle_attente", 100, "ECO")
        cmd = result["commandes"][0]
        assert cmd["puissance_pct"] <= 60

    def test_power_clamped_at_100(self):
        from tools.clim_controller import control_clim
        result = control_clim("salle_attente", 150, "COOL")
        cmd = result["commandes"][0]
        assert cmd["puissance_pct"] <= 100

    def test_all_zones_command(self):
        from tools.clim_controller import control_clim
        from config.zones_config import ZONES
        result = control_clim("all", 50, "COOL")
        assert len(result["commandes"]) == len(ZONES)


class TestWeatherFetcher:
    def test_get_weather_returns_temperature(self):
        from tools.weather_fetcher import get_weather
        result = get_weather()
        assert "temperature_ext_c" in result
        assert -10 <= result["temperature_ext_c"] <= 55

    def test_weather_has_timestamp(self):
        from tools.weather_fetcher import get_weather
        result = get_weather()
        assert "timestamp" in result


class TestScheduleChecker:
    def test_check_schedule_returns_periode(self):
        from tools.schedule_checker import check_schedule
        result = check_schedule()
        assert "periode_actuelle" in result
        assert "heure_actuelle" in result

    def test_heure_format(self):
        from tools.schedule_checker import check_schedule
        result = check_schedule()
        h = result["heure_actuelle"]
        assert len(h) == 5 and h[2] == ":"


class TestToolRegistry:
    def test_all_tools_registered(self):
        from tools.tool_registry import TOOL_MAP, ALL_TOOL_SCHEMAS
        schema_names = {s["name"] for s in ALL_TOOL_SCHEMAS}
        map_names    = set(TOOL_MAP.keys())
        assert schema_names == map_names, \
            f"Incohérence : schemas={schema_names}, map={map_names}"

    def test_execute_known_tool(self):
        from tools.tool_registry import execute_tool
        result = execute_tool("check_schedule", {})
        assert result  # non vide
        import json
        data = json.loads(result)
        assert "periode_actuelle" in data

    def test_execute_unknown_tool_returns_error(self):
        from tools.tool_registry import execute_tool
        import json
        result = json.loads(execute_tool("outil_inexistant", {}))
        assert "erreur" in result
