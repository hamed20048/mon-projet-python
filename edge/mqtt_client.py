"""
edge/mqtt_client.py
====================
Client MQTT pour la communication avec les capteurs et actionneurs IoT.
MQTT est le protocole standard des objets connectés : léger, fiable,
parfait pour Raspberry Pi ↔ capteurs.

MODE SIMULATION : stocke les messages en mémoire (pas de broker MQTT réel).
🔧 REMPLACER : brancher un vrai broker Mosquitto sur le réseau du cabinet.
"""

import json
import logging
import threading
from datetime import datetime
from typing import Callable

from config.settings import SIMULATION_MODE

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# TOPICS MQTT (convention de nommage)
# ─────────────────────────────────────────────
TOPIC_TEMP        = "cabinet/sensor/temperature/{zone_id}"
TOPIC_PRESENCE    = "cabinet/sensor/presence/{zone_id}"
TOPIC_CLIM_CMD    = "cabinet/clim/command/{zone_id}"
TOPIC_CLIM_STATE  = "cabinet/clim/state/{zone_id}"
TOPIC_ALERT       = "cabinet/alert"
TOPIC_HEARTBEAT   = "cabinet/agent/heartbeat"


class MQTTClient:
    """
    Client MQTT avec simulation intégrée.
    En simulation : utilise un dict en mémoire au lieu d'un vrai broker.
    En production : se connecte à Mosquitto (ou autre broker).
    """

    def __init__(self):
        self._connected      = False
        self._subscriptions: dict[str, list[Callable]] = {}
        self._last_messages: dict[str, dict]           = {}   # cache simulation
        self._client         = None
        self._lock           = threading.Lock()

    def connect(self, host: str = "localhost", port: int = 1883,
                user: str = "", password: str = "") -> bool:
        """
        Connexion au broker MQTT.
        🔧 REMPLACER : décommenter le bloc paho-mqtt ci-dessous.
        """
        if SIMULATION_MODE:
            logger.info("MQTT : mode simulation (pas de broker réel)")
            self._connected = True
            return True

        # ════════════════════════════════════════════════════
        # 🔧 DÉCOMMENTER pour le vrai broker MQTT :
        # ════════════════════════════════════════════════════
        # import paho.mqtt.client as mqtt
        #
        # self._client = mqtt.Client(client_id="clim-agent")
        # if user:
        #     self._client.username_pw_set(user, password)
        # self._client.on_connect    = self._on_connect
        # self._client.on_message    = self._on_message
        # self._client.on_disconnect = self._on_disconnect
        #
        # try:
        #     self._client.connect(host, port, keepalive=60)
        #     self._client.loop_start()
        #     self._connected = True
        #     logger.info(f"MQTT connecté : {host}:{port}")
        #     return True
        # except Exception as e:
        #     logger.error(f"Erreur connexion MQTT : {e}")
        #     return False
        # ════════════════════════════════════════════════════

        logger.warning("MQTT réel non implémenté — utilisez SIMULATION_MODE=True")
        return False

    def publish(self, topic: str, payload: dict, qos: int = 1) -> bool:
        """Publie un message sur un topic MQTT."""
        message = json.dumps(payload, ensure_ascii=False, default=str)

        if SIMULATION_MODE:
            with self._lock:
                self._last_messages[topic] = {
                    "payload":   payload,
                    "timestamp": datetime.now().isoformat(),
                }
            # Appeler les subscribers locaux (simulation)
            self._dispatch(topic, payload)
            logger.debug(f"MQTT [SIM] → {topic} : {message[:80]}")
            return True

        if self._client and self._connected:
            result = self._client.publish(topic, message, qos=qos)
            return result.rc == 0

        return False

    def subscribe(self, topic: str, callback: Callable) -> bool:
        """Souscrit à un topic MQTT avec un callback."""
        with self._lock:
            if topic not in self._subscriptions:
                self._subscriptions[topic] = []
            self._subscriptions[topic].append(callback)

        if not SIMULATION_MODE and self._client:
            self._client.subscribe(topic)

        logger.debug(f"MQTT abonné : {topic}")
        return True

    def get_last(self, topic: str) -> dict | None:
        """Retourne le dernier message reçu sur un topic (simulation + cache)."""
        with self._lock:
            return self._last_messages.get(topic)

    def publish_clim_command(self, zone_id: str, puissance: int, mode: str):
        """Raccourci pour envoyer une commande climatisation."""
        topic = TOPIC_CLIM_CMD.format(zone_id=zone_id)
        self.publish(topic, {
            "puissance_pct": puissance,
            "mode":          mode,
            "timestamp":     datetime.now().isoformat(),
        })

    def publish_heartbeat(self, cycle: int, score: float):
        """Heartbeat périodique de l'agent."""
        self.publish(TOPIC_HEARTBEAT, {
            "cycle":      cycle,
            "score":      score,
            "timestamp":  datetime.now().isoformat(),
        }, qos=0)

    def disconnect(self):
        if self._client:
            self._client.loop_stop()
            self._client.disconnect()
        self._connected = False
        logger.info("MQTT déconnecté")

    # ─────────────────────────────────────────────
    # CALLBACKS INTERNES
    # ─────────────────────────────────────────────
    def _dispatch(self, topic: str, payload: dict):
        """Dispatch local des messages en simulation."""
        with self._lock:
            callbacks = self._subscriptions.get(topic, [])
        for cb in callbacks:
            try:
                cb(topic, payload)
            except Exception as e:
                logger.error(f"Erreur callback MQTT {topic} : {e}")

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self._connected = True
            logger.info("MQTT connecté au broker")
        else:
            logger.error(f"MQTT connexion refusée : code {rc}")

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode())
            with self._lock:
                self._last_messages[msg.topic] = {
                    "payload":   payload,
                    "timestamp": datetime.now().isoformat(),
                }
            self._dispatch(msg.topic, payload)
        except Exception as e:
            logger.error(f"Erreur traitement message MQTT : {e}")

    def _on_disconnect(self, client, userdata, rc):
        self._connected = False
        if rc != 0:
            logger.warning(f"MQTT déconnexion inattendue (rc={rc}) — tentative reconnexion")


# Instance singleton
_mqtt_client: MQTTClient | None = None


def get_mqtt_client() -> MQTTClient:
    global _mqtt_client
    if _mqtt_client is None:
        _mqtt_client = MQTTClient()
    return _mqtt_client
