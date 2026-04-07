"""
config/energy_tariffs.py
=========================
Tarifs électriques par tranche horaire (STEG Tunisie).
L'agent exploite les heures creuses pour pré-refroidir à moindre coût.
🔧 REMPLACER : tarifs réels selon contrat STEG du cabinet
"""

from datetime import datetime
from dataclasses import dataclass


@dataclass
class Tarif:
    nom:          str
    prix_kwh_tnd: float   # prix en dinars tunisiens
    couleur:      str     # "vert"=économique | "orange"=normal | "rouge"=cher


# 🔧 REMPLACER par les vrais tarifs STEG du contrat
TARIFS = {
    "heure_creuse":        Tarif("Heure creuse",        0.085, "vert"),
    "heure_normale":       Tarif("Heure normale",       0.155, "orange"),
    "heure_pointe":        Tarif("Heure de pointe",     0.230, "rouge"),
}

# Plages horaires (heure début, heure fin) → tarif
# 🔧 REMPLACER selon le contrat STEG réel
PLAGES_HORAIRES = [
    ((22, 0),  (6, 0),   "heure_creuse"),    # 22h → 6h  : très économique
    ((6, 0),   (8, 0),   "heure_normale"),   # 6h  → 8h
    ((8, 0),   (10, 0),  "heure_pointe"),    # 8h  → 10h : pointe matin
    ((10, 0),  (12, 0),  "heure_normale"),
    ((12, 0),  (14, 0),  "heure_creuse"),    # pause midi
    ((14, 0),  (17, 0),  "heure_pointe"),    # 14h → 17h : pointe après-midi
    ((17, 0),  (19, 0),  "heure_normale"),
    ((19, 0),  (22, 0),  "heure_normale"),
]

# Puissance moyenne de la clim (kW) — 🔧 REMPLACER selon modèle réel
PUISSANCE_CLIM_KW = 2.5


def get_tarif_actuel() -> dict:
    """Retourne le tarif électrique en ce moment."""
    now = datetime.now()
    h, m = now.hour, now.minute
    now_min = h * 60 + m

    for (dh, dm), (fh, fm), cle in PLAGES_HORAIRES:
        debut = dh * 60 + dm
        fin   = fh * 60 + fm
        if fin < debut:   # plage à cheval sur minuit
            if now_min >= debut or now_min < fin:
                tarif = TARIFS[cle]
                return {"cle": cle, "nom": tarif.nom, "prix": tarif.prix_kwh_tnd, "couleur": tarif.couleur}
        else:
            if debut <= now_min < fin:
                tarif = TARIFS[cle]
                return {"cle": cle, "nom": tarif.nom, "prix": tarif.prix_kwh_tnd, "couleur": tarif.couleur}

    tarif = TARIFS["heure_normale"]
    return {"cle": "heure_normale", "nom": tarif.nom, "prix": tarif.prix_kwh_tnd, "couleur": tarif.couleur}


def calcul_cout_horaire(puissance_pct: float) -> float:
    """Calcule le coût en TND pour 1 heure à puissance donnée (0-100)."""
    tarif   = get_tarif_actuel()
    kw_reel = PUISSANCE_CLIM_KW * (puissance_pct / 100)
    return round(kw_reel * tarif["prix"], 4)
