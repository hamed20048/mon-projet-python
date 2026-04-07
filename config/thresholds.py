"""
config/thresholds.py
====================
Tous les seuils de décision de l'agent.
Modifier ici sans toucher à la logique.
"""

# ── Températures (°C) ──────────────────────────────────────────────────────
TEMP_CONFORT_MIN   = 22.0   # en dessous : risque trop froid
TEMP_CONFORT_MAX   = 26.0   # au dessus  : inconfort patients
TEMP_ALARM_HAUTE   = 32.0   # alerte chaleur excessive
TEMP_ALARM_BASSE   = 18.0   # alerte froid excessif
TEMP_PRECOOL_DELTA = 1.5    # on démarre le pré-cool si temp > cible + delta
HYSTERESIS         = 0.5    # évite oscillations ON/OFF répétées

# ── Puissance climatisation (%) ─────────────────────────────────────────────
POWER_MIN_PCT   = 20    # puissance minimale pour éviter le cyclage
POWER_MAX_PCT   = 100   # puissance maximale autorisée
POWER_ECO_MAX   = 60    # puissance max en mode ECO (économie)
POWER_STEP      = 10    # incrément de changement progressif

# ── Présence ────────────────────────────────────────────────────────────────
PRESENCE_TIMEOUT_MIN  = 10  # minutes sans détection → considérer zone vide
MAX_PATIENTS_ATTENTE  = 8   # capacité max salle d'attente (adapte la puissance)

# ── Apprentissage ────────────────────────────────────────────────────────────
LEARNING_WINDOW_DAYS  = 30  # jours d'historique pour apprendre les patterns
MIN_SAMPLES_LEARNING  = 10  # échantillons minimum avant d'appliquer un pattern

# ── Alertes ─────────────────────────────────────────────────────────────────
ALERT_REPEAT_MIN      = 30  # ne pas répéter la même alerte avant 30 min
SENSOR_TIMEOUT_MIN    = 5   # capteur considéré HS si pas de données depuis N min
