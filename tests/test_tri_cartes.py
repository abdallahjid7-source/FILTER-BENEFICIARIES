"""Tests unitaires pour tri_cartes."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tri_cartes import (
    normaliser,
    trouver_correspondances,
    anonymiser_extrait,
    charger_mots_cles,
)


def test_normaliser_casse():
    assert normaliser("HAIDARA") == "haidara"


def test_normaliser_accents():
    assert normaliser("HAÏDARA") == normaliser("HAIDARA")
    assert normaliser("Éducation") == "education"


def test_normaliser_espaces():
    assert normaliser("  Trop   d'espaces  ") == "trop d'espaces"


def test_trouver_correspondances_simple():
    texte = "Nom : HAIDARA Abdoulaye, matricule 12345"
    assert trouver_correspondances(texte, ["HAIDARA"]) == ["HAIDARA"]


def test_trouver_correspondances_insensible_casse_accents():
    texte = "Nom : haidara abdoulaye"
    assert trouver_correspondances(texte, ["HAÏDARA"]) == ["HAÏDARA"]


def test_trouver_correspondances_numerique():
    """Test du cas qui plantait dans le code original."""
    texte = "Matricule : 12345 — Bénéficiaire actif"
    # Les mots-clés arrivent toujours en str grâce à charger_mots_cles
    assert trouver_correspondances(texte, ["12345"]) == ["12345"]


def test_anonymiser_extrait_court():
    assert anonymiser_extrait("Texte court") == "Texte court"


def test_anonymiser_extrait_long():
    long = "x" * 200
    assert anonymiser_extrait(long).endswith("…")
    assert len(anonymiser_extrait(long)) <= 81


def test_charger_mots_cles_ignore_int(tmp_path):
    """Régression du bug AttributeError: 'int' object has no attribute 'lower'."""
    import pandas as pd
    fichier = tmp_path / "mots.xlsx"
    df = pd.DataFrame({"mot_cle": ["HAIDARA", 12345, "TRAORE", None, ""]})
    df.to_excel(fichier, index=False)

    mots = charger_mots_cles(fichier)
    assert "HAIDARA" in mots
    assert "12345" in mots
    assert "TRAORE" in mots
    # Les vides et None sont filtrés
    assert "" not in mots
    assert len(mots) == 3


def test_charger_mots_cles_deduplique(tmp_path):
    import pandas as pd
    fichier = tmp_path / "mots.xlsx"
    df = pd.DataFrame({"mot_cle": ["HAIDARA", "haidara", "HAIDARA"]})
    df.to_excel(fichier, index=False)

    mots = charger_mots_cles(fichier)
    assert len(mots) == 1
