"""
edge/gpio_interface.py
=======================
Interface GPIO pour le Raspberry Pi.
Abstraction qui permet de travailler en simulation sur PC
et de basculer vers le vrai GPIO sans changer le reste du code.

Composants supportés :
  - DHT22 : température + humidité
  - PIR HC-SR501 : capteur de présence infrarouge
  - Relais : commande d'appareils (clim, ventilation)
  - Bouton : override manuel
  - LED RGB : statut visuel de l'agent

🔧 REMPLACER : activer le vrai GPIO quand le hardware est branché.
"""

import logging
import random
from datetime import datetime
from config.settings import SIMULATION_MODE

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# PINS GPIO (BCM numbering)
# 🔧 REMPLACER selon votre câblage réel
# ─────────────────────────────────────────────
PIN_DHT22_SALLE_ATTENTE   = 4    # GPIO4  — capteur temp salle d'attente
PIN_DHT22_CONSULTATION_1  = 5    # GPIO5  — capteur temp consultation
PIN_DHT22_BUREAU          = 6    # GPIO6  — capteur temp bureau

PIN_PIR_SALLE_ATTENTE     = 17   # GPIO17 — présence salle d'attente
PIN_PIR_CONSULTATION_1    = 27   # GPIO27 — présence consultation
PIN_PIR_BUREAU            = 22   # GPIO22 — présence bureau

PIN_RELAY_CLIM_ZONE1      = 23   # GPIO23 — relais clim salle d'attente
PIN_RELAY_CLIM_ZONE2      = 24   # GPIO24 — relais clim consultation
PIN_RELAY_CLIM_ZONE3      = 25   # GPIO25 — relais clim bureau

PIN_BUTTON_OVERRIDE       = 18   # GPIO18 — bouton override manuel
PIN_LED_STATUS_R          = 12   # GPIO12 — LED rouge (alerte)
PIN_LED_STATUS_G          = 16   # GPIO16 — LED verte (OK)
PIN_LED_STATUS_B          = 20   # GPIO20 — LED bleue (mode ECO)


class GPIOInterface:
    """
    Abstraction GPIO avec simulation intégrée.
    L'API est identique simulation/production.
    """

    def __init__(self):
        self._gpio_available = False
        self._relay_states: dict[int, bool] = {}
        self._led_states:   dict[str, bool]  = {"r": False, "g": False, "b": False}

        if not SIMULATION_MODE:
            self._init_gpio()
        else:
            logger.info("GPIO : mode simulation (pas de Raspberry Pi)")

    def _init_gpio(self):
        """
        🔧 REMPLACER : initialisation réelle GPIO.
        Décommenter quand les librairies RPi.GPIO sont installées.
        """
        try:
            # import RPi.GPIO as GPIO
            # GPIO.setmode(GPIO.BCM)
            # GPIO.setwarnings(False)
            #
            # # Configurer les pins en entrée
            # for pin in [PIN_PIR_SALLE_ATTENTE, PIN_PIR_CONSULTATION_1,
            #             PIN_PIR_BUREAU, PIN_BUTTON_OVERRIDE]:
            #     GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
            #
            # # Configurer les relais en sortie (HIGH = OFF pour relais NO)
            # for pin in [PIN_RELAY_CLIM_ZONE1, PIN_RELAY_CLIM_ZONE2, PIN_RELAY_CLIM_ZONE3]:
            #     GPIO.setup(pin, GPIO.OUT, initial=GPIO.HIGH)
            #
            # # LEDs
            # for pin in [PIN_LED_STATUS_R, PIN_LED_STATUS_G, PIN_LED_STATUS_B]:
            #     GPIO.setup(pin, GPIO.OUT, initial=GPIO.LOW)
            #
            # self._gpio_available = True
            # logger.info("GPIO initialisé avec succès")

            logger.warning("GPIO réel non activé — décommenter le bloc dans _init_gpio()")
        except ImportError:
            logger.error("RPi.GPIO non installé — pip install RPi.GPIO")
        except Exception as e:
            logger.error(f"Erreur init GPIO : {e}")

    # ─────────────────────────────────────────────
    # LECTURE CAPTEURS
    # ─────────────────────────────────────────────
    def read_dht22(self, zone_id: str) -> dict:
        """
        Lit un capteur DHT22 (température + humidité).
        🔧 REMPLACER le bloc simulation par la vraie lecture.
        """
        if SIMULATION_MODE:
            # Valeurs simulées réalistes
            import math
            h = datetime.now().hour
            t = round(22 + 6 * math.sin(math.pi * h / 12) + random.uniform(-0.5, 0.5), 1)
            return {
                "temperature_c": t,
                "humidite_pct":  round(45 + random.uniform(-5, 5), 1),
                "zone_id":       zone_id,
                "statut":        "ok",
                "source":        "simulation",
            }

        # 🔧 VRAI DHT22 :
        # import adafruit_dht, board
        # pin_map = {
        #     "salle_attente":  board.D4,
        #     "consultation_1": board.D5,
        #     "bureau":         board.D6,
        # }
        # dht = adafruit_dht.DHT22(pin_map[zone_id])
        # try:
        #     return {
        #         "temperature_c": dht.temperature,
        #         "humidite_pct":  dht.humidity,
        #         "zone_id":       zone_id,
        #         "statut":        "ok",
        #         "source":        "dht22_gpio",
        #     }
        # except Exception as e:
        #     return {"zone_id": zone_id, "statut": "erreur", "erreur": str(e)}

        raise NotImplementedError("DHT22 réel non configuré")

    def read_pir(self, zone_id: str) -> bool:
        """
        Lit un capteur PIR (présence).
        Retourne True si mouvement détecté.
        🔧 REMPLACER par lecture GPIO réelle.
        """
        if SIMULATION_MODE:
            h = datetime.now().hour
            # PIR actif pendant les heures d'ouverture
            return (8 <= h <= 18) and random.random() > 0.3

        # 🔧 VRAI PIR :
        # import RPi.GPIO as GPIO
        # pin_map = {
        #     "salle_attente":  PIN_PIR_SALLE_ATTENTE,
        #     "consultation_1": PIN_PIR_CONSULTATION_1,
        #     "bureau":         PIN_PIR_BUREAU,
        # }
        # return GPIO.input(pin_map[zone_id]) == GPIO.HIGH

        raise NotImplementedError("PIR réel non configuré")

    def read_button(self) -> bool:
        """
        Lit l'état du bouton d'override manuel.
        Retourne True si le bouton est pressé.
        🔧 REMPLACER par lecture GPIO réelle.
        """
        if SIMULATION_MODE:
            return False   # Jamais pressé en simulation

        # 🔧 VRAI bouton :
        # import RPi.GPIO as GPIO
        # return GPIO.input(PIN_BUTTON_OVERRIDE) == GPIO.LOW   # actif bas

        raise NotImplementedError("Bouton réel non configuré")

    # ─────────────────────────────────────────────
    # COMMANDE ACTIONNEURS
    # ─────────────────────────────────────────────
    def set_relay(self, zone_id: str, active: bool) -> bool:
        """
        Active ou désactive un relais (commande clim via relais).
        🔧 REMPLACER par commande GPIO réelle.
        """
        pin_map = {
            "salle_attente":  PIN_RELAY_CLIM_ZONE1,
            "consultation_1": PIN_RELAY_CLIM_ZONE2,
            "bureau":         PIN_RELAY_CLIM_ZONE3,
        }
        pin = pin_map.get(zone_id)
        if not pin:
            return False

        if SIMULATION_MODE:
            self._relay_states[pin] = active
            logger.debug(f"Relais {zone_id} (pin {pin}) → {'ON' if active else 'OFF'} [SIM]")
            return True

        # 🔧 VRAI relais (NO = Normalement Ouvert, LOW=ON, HIGH=OFF) :
        # import RPi.GPIO as GPIO
        # GPIO.output(pin, GPIO.LOW if active else GPIO.HIGH)
        # self._relay_states[pin] = active
        # return True

        raise NotImplementedError("Relais réel non configuré")

    def set_status_led(self, couleur: str, active: bool):
        """
        Contrôle la LED de statut RGB.
        couleur : 'r' (alerte) | 'g' (OK) | 'b' (ECO)
        🔧 REMPLACER par GPIO réelle.
        """
        self._led_states[couleur] = active
        if not SIMULATION_MODE:
            pass   # 🔧 GPIO.output(pin, GPIO.HIGH if active else GPIO.LOW)

    def set_status_ok(self):
        """LED verte = agent fonctionne normalement."""
        self.set_status_led("r", False)
        self.set_status_led("g", True)
        self.set_status_led("b", False)

    def set_status_eco(self):
        """LED bleue = mode économique."""
        self.set_status_led("r", False)
        self.set_status_led("g", False)
        self.set_status_led("b", True)

    def set_status_alert(self):
        """LED rouge = alerte."""
        self.set_status_led("r", True)
        self.set_status_led("g", False)
        self.set_status_led("b", False)

    def cleanup(self):
        """Nettoyer le GPIO proprement à l'arrêt."""
        if self._gpio_available:
            pass   # 🔧 GPIO.cleanup()
        logger.info("GPIO nettoyé")


# Instance singleton
_gpio: GPIOInterface | None = None


def get_gpio() -> GPIOInterface:
    global _gpio
    if _gpio is None:
        _gpio = GPIOInterface()
    return _gpio
