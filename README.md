# CLIM-AI — Agent de Climatisation Intelligente pour Cabinet Médical

Système de gestion autonome de climatisation basé sur un agent IA agentique.
Optimise le confort des patients **et** les coûts énergétiques en temps réel.

---

## Architecture

```
cabinet_clim_agent/
├── config/              ← Paramètres métier (horaires, zones, tarifs)
├── agent/               ← Cerveau agentique (LLM + boucle + décision)
├── tools/               ← Outils appelables par l'agent (capteurs, clim)
├── memory/              ← Mémoire court/long terme + apprentissage
├── edge/                ← Spécifique Raspberry Pi (GPIO, MQTT, watchdog)
├── dashboard/           ← API REST + rapports + notifications
├── tests/               ← Tests unitaires complets
└── main.py              ← Point d'entrée
```

---

## Installation rapide

```bash
# 1. Cloner le projet
git clone <url> cabinet_clim_agent
cd cabinet_clim_agent

# 2. Environnement virtuel
python3 -m venv venv
source venv/bin/activate        # Linux/Mac
# venv\Scripts\activate         # Windows

# 3. Dépendances
pip install -r requirements.txt

# 4. Configuration
cp .env.example .env
# Éditer .env et mettre votre clé API Anthropic
nano .env

# 5. Lancer en simulation
python main.py

# 6. Vérifier le dashboard
# Ouvrir http://localhost:8000
```

---

## Configuration du cabinet

### Horaires (obligatoire)
Éditer `config/cabinet_schedule.py` :
```python
HORAIRES_SEMAINE = {
    0: DaySchedule(time(8, 0), time(18, 30), time(12, 30), time(14, 0), True, "lourde"),
    # ... adapter selon les vrais horaires du cabinet
}
```

### Zones physiques
Éditer `config/zones_config.py` :
```python
ZONES = {
    "salle_attente": Zone(
        nom="Salle d'attente",
        surface_m2=20.0,
        temp_cible=24.0,
        # ... adapter selon le plan du cabinet
    ),
}
```

### Tarifs électriques (STEG)
Éditer `config/energy_tariffs.py` avec les vrais tarifs du contrat.

---

## Modes d'exécution

```bash
# Mode simulation (développement — pas besoin de hardware)
python main.py

# Mode Edge production (Raspberry Pi avec capteurs branchés)
python main.py --mode=edge

# Logs détaillés (debug)
python main.py --debug

# Forcer l'apprentissage des patterns et quitter
python main.py --learn

# Sans dashboard API
python main.py --no-dashboard
```

---

## API Dashboard

Le dashboard tourne sur `http://localhost:8000`.

| Endpoint | Méthode | Description |
|----------|---------|-------------|
| `/status` | GET | État complet de l'agent et des zones |
| `/history?heures=24` | GET | Historique des décisions |
| `/stats?jours=7` | GET | Statistiques de consommation |
| `/manual/override?actif=true` | POST | Activer/désactiver override manuel |
| `/learning/trigger` | POST | Forcer l'apprentissage |
| `/health` | GET | État de santé de l'agent |

---

## Tests

```bash
# Tous les tests (mode simulation)
python -m pytest tests/ -v

# Un module spécifique
python -m pytest tests/test_tools.py -v
python -m pytest tests/test_agent.py -v
python -m pytest tests/test_config.py -v
```

---

## Passage en production (Raspberry Pi)

### 1. Installer les dépendances hardware
```bash
# Décommenter dans requirements.txt :
# RPi.GPIO, adafruit-circuitpython-dht, paho-mqtt

pip install RPi.GPIO adafruit-circuitpython-dht paho-mqtt
```

### 2. Activer le vrai GPIO
Dans chaque fichier `tools/`, chercher les blocs marqués :
```
🔧 REMPLACER : ...
```
Et décommenter le code réel correspondant.

### 3. Configurer MQTT (optionnel)
```bash
# Installer Mosquitto sur le Raspberry Pi
sudo apt install mosquitto mosquitto-clients
sudo systemctl enable mosquitto
```

### 4. Lancer comme service système
```bash
# Copier le fichier service
sudo cp clim-agent.service /etc/systemd/system/
sudo systemctl enable clim-agent
sudo systemctl start clim-agent

# Voir les logs
sudo journalctl -u clim-agent -f
```

### 5. Branchement GPIO (référence)

| Composant | Pin GPIO (BCM) | Description |
|-----------|---------------|-------------|
| DHT22 Salle attente | GPIO4 | Temp + humidité |
| DHT22 Consultation | GPIO5 | Temp + humidité |
| DHT22 Bureau | GPIO6 | Temp + humidité |
| PIR Salle attente | GPIO17 | Détection présence |
| PIR Consultation | GPIO27 | Détection présence |
| PIR Bureau | GPIO22 | Détection présence |
| Relais Clim Zone 1 | GPIO23 | Commande climatisation |
| Relais Clim Zone 2 | GPIO24 | Commande climatisation |
| Bouton override | GPIO18 | Contrôle manuel |
| LED Statut R/G/B | GPIO12/16/20 | Statut visuel |

---

## Comment l'agent apprend

L'agent utilise `memory/pattern_learner.py` pour apprendre les patterns :

1. **Collecte** : chaque décision est sauvegardée dans SQLite avec
   température, présence, puissance et score de confort.

2. **Apprentissage** : toutes les 50 itérations, l'agent analyse l'historique
   et calcule la puissance optimale par créneau horaire × jour de semaine.

3. **Application** : les patterns appris enrichissent le system prompt,
   permettant des décisions plus précises avec le temps.

Plus l'agent tourne, meilleur il devient.

---

## Dépannage

**L'agent ne démarre pas :**
- Vérifier que `ANTHROPIC_API_KEY` est dans `.env`
- Vérifier la connectivité internet : `curl https://api.anthropic.com`

**Données de capteurs manquantes :**
- En simulation : les données sont générées automatiquement
- En production : vérifier le câblage GPIO et les IDs dans `zones_config.py`

**Dashboard inaccessible :**
- Vérifier que le port 8000 est libre : `lsof -i :8000`
- Essayer avec `--no-dashboard` pour isoler le problème

---

## Fichiers à ne jamais commiter

```
.env                    # clés API
data/agent_memory.db    # base de données locale
logs/                   # logs applicatifs
```

Ajouter au `.gitignore` :
```
.env
data/
logs/
__pycache__/
*.pyc
venv/
```
