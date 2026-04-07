"""
memory/long_term.py
====================
Mémoire persistante sur disque (SQLite).
Stocke toutes les décisions, mesures et évaluations.
Survit aux redémarrages. Source principale pour l'apprentissage.
"""

import sqlite3
import json
import logging
from datetime import datetime, timedelta
from contextlib import contextmanager
from config.settings import DB_PATH

logger = logging.getLogger(__name__)


class LongTermMemory:
    def __init__(self):
        self._init_db()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self):
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS decisions (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp   TEXT NOT NULL,
                    periode     TEXT,
                    zone_id     TEXT,
                    puissance_pct INTEGER,
                    mode        TEXT,
                    temp_avant  REAL,
                    temp_apres  REAL,
                    presence    INTEGER,
                    tarif       TEXT,
                    cout_tnd    REAL,
                    justification TEXT,
                    score_confort REAL
                );

                CREATE TABLE IF NOT EXISTS mesures (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp   TEXT NOT NULL,
                    zone_id     TEXT,
                    temperature REAL,
                    humidite    REAL,
                    presence    INTEGER,
                    consommation_kw REAL,
                    temp_ext    REAL
                );

                CREATE TABLE IF NOT EXISTS alertes (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp   TEXT NOT NULL,
                    niveau      TEXT,
                    message     TEXT,
                    zone_id     TEXT
                );

                CREATE TABLE IF NOT EXISTS patterns (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    heure_slot  INTEGER,
                    jour_semaine INTEGER,
                    presence_moy REAL,
                    temp_moy    REAL,
                    puissance_optimale REAL,
                    nb_echantillons INTEGER,
                    updated_at  TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_decisions_ts ON decisions(timestamp);
                CREATE INDEX IF NOT EXISTS idx_mesures_ts ON mesures(timestamp);
            """)
        logger.info(f"Base de données initialisée : {DB_PATH}")

    # ── Enregistrement ──────────────────────────────────────────────────────

    def save_decision(self, zone_id: str, puissance_pct: int, mode: str,
                      periode: str, temp_avant: float, presence: int,
                      tarif: str, cout_tnd: float, justification: str,
                      score_confort: float = 0.0):
        with self._conn() as conn:
            conn.execute(
                """INSERT INTO decisions
                   (timestamp,zone_id,puissance_pct,mode,periode,temp_avant,
                    presence,tarif,cout_tnd,justification,score_confort)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (datetime.now().isoformat(), zone_id, puissance_pct, mode,
                 periode, temp_avant, presence, tarif, cout_tnd,
                 justification, score_confort)
            )

    def save_mesure(self, zone_id: str, temperature: float, humidite: float,
                    presence: int, consommation_kw: float, temp_ext: float):
        with self._conn() as conn:
            conn.execute(
                """INSERT INTO mesures
                   (timestamp,zone_id,temperature,humidite,presence,consommation_kw,temp_ext)
                   VALUES (?,?,?,?,?,?,?)""",
                (datetime.now().isoformat(), zone_id, temperature, humidite,
                 presence, consommation_kw, temp_ext)
            )

    def save_alerte(self, niveau: str, message: str, zone_id: str = ""):
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO alertes (timestamp,niveau,message,zone_id) VALUES (?,?,?,?)",
                (datetime.now().isoformat(), niveau, message, zone_id)
            )

    # ── Lecture et statistiques ──────────────────────────────────────────────

    def get_decisions_recentes(self, heures: int = 24) -> list[dict]:
        since = (datetime.now() - timedelta(hours=heures)).isoformat()
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM decisions WHERE timestamp > ? ORDER BY timestamp DESC LIMIT 100",
                (since,)
            ).fetchall()
        return [dict(r) for r in rows]

    def get_stats_journalieres(self, jours: int = 7) -> dict:
        since = (datetime.now() - timedelta(days=jours)).isoformat()
        with self._conn() as conn:
            row = conn.execute(
                """SELECT
                     AVG(puissance_pct)  as pct_moy,
                     SUM(cout_tnd)       as cout_total,
                     AVG(score_confort)  as confort_moy,
                     COUNT(*)            as nb_decisions
                   FROM decisions WHERE timestamp > ?""",
                (since,)
            ).fetchone()
        return dict(row) if row else {}

    def get_consommation_par_heure(self, jours: int = 30) -> list[dict]:
        since = (datetime.now() - timedelta(days=jours)).isoformat()
        with self._conn() as conn:
            rows = conn.execute(
                """SELECT strftime('%H', timestamp) as heure,
                          AVG(consommation_kw) as conso_moy,
                          COUNT(*) as nb
                   FROM mesures WHERE timestamp > ?
                   GROUP BY heure ORDER BY heure""",
                (since,)
            ).fetchall()
        return [dict(r) for r in rows]

    def upsert_pattern(self, heure_slot: int, jour_semaine: int,
                       presence_moy: float, temp_moy: float, puissance_opt: float,
                       nb_echantillons: int):
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT id FROM patterns WHERE heure_slot=? AND jour_semaine=?",
                (heure_slot, jour_semaine)
            ).fetchone()
            if existing:
                conn.execute(
                    """UPDATE patterns SET presence_moy=?,temp_moy=?,
                       puissance_optimale=?,nb_echantillons=?,updated_at=?
                       WHERE id=?""",
                    (presence_moy, temp_moy, puissance_opt, nb_echantillons,
                     datetime.now().isoformat(), existing["id"])
                )
            else:
                conn.execute(
                    """INSERT INTO patterns
                       (heure_slot,jour_semaine,presence_moy,temp_moy,
                        puissance_optimale,nb_echantillons,updated_at)
                       VALUES (?,?,?,?,?,?,?)""",
                    (heure_slot, jour_semaine, presence_moy, temp_moy,
                     puissance_opt, nb_echantillons, datetime.now().isoformat())
                )

    def get_pattern(self, heure_slot: int, jour_semaine: int) -> dict | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM patterns WHERE heure_slot=? AND jour_semaine=?",
                (heure_slot, jour_semaine)
            ).fetchone()
        return dict(row) if row else None
