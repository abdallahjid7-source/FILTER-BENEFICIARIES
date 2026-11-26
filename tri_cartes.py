#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tri Cartes Bénéficiaires — Outil de tri et d'extraction de cartes
depuis des documents PDF à partir d'une liste de mots-clés.

Conçu pour les opérations humanitaires et de développement (bénéficiaires,
bourses, partenaires) avec traçabilité, rapport d'audit et respect des
principes de protection des données.

Auteur : Abdoulaye HAIDARA — Samtech (Bamako, Mali)
Licence : MIT
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Iterable

import fitz  # PyMuPDF
import pandas as pd
from tqdm import tqdm


# ---------------------------------------------------------------------------
# Modèles de données
# ---------------------------------------------------------------------------

@dataclass
class Match:
    """Une correspondance trouvée (une carte extraite)."""
    fichier_source: str
    page: int
    index_carte: int
    mots_cles_trouves: list[str]
    extrait_texte: str
    hash_contenu: str


@dataclass
class RapportTri:
    """Rapport d'audit complet d'une session de tri."""
    date_execution: str
    operateur: str
    dossier_source: str
    fichier_mots_cles: str
    fichier_sortie: str
    nb_fichiers_traites: int = 0
    nb_pages_traitees: int = 0
    nb_cartes_analysees: int = 0
    nb_correspondances: int = 0
    nb_doublons_ignores: int = 0
    nb_erreurs: int = 0
    mots_cles_utilises: list[str] = field(default_factory=list)
    frequence_mots_cles: dict[str, int] = field(default_factory=dict)
    correspondances: list[Match] = field(default_factory=list)
    erreurs: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Journalisation (audit trail)
# ---------------------------------------------------------------------------

def configurer_logger(dossier_sortie: Path, verbeux: bool = False) -> logging.Logger:
    """Initialise un journal horodaté pour la traçabilité."""
    dossier_sortie.mkdir(parents=True, exist_ok=True)
    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    chemin_log = dossier_sortie / f"audit_{horodatage}.log"

    logger = logging.getLogger("tri_cartes")
    logger.setLevel(logging.DEBUG if verbeux else logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    fh = logging.FileHandler(chemin_log, encoding="utf-8")
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(formatter)
    logger.addHandler(sh)

    logger.info("Journal d'audit démarré : %s", chemin_log)
    return logger


# ---------------------------------------------------------------------------
# Chargement des mots-clés (correctif du bug original)
# ---------------------------------------------------------------------------

def charger_mots_cles(
    fichier_excel: Path,
    colonne: str = "mot_cle",
    logger: logging.Logger | None = None,
) -> list[str]:
    """
    Charge les mots-clés depuis un fichier Excel ou CSV.

    Correction du bug d'origine : les entiers (par ex. numéros d'identification
    de bénéficiaires) sont convertis en chaînes avant le `.lower()`.
    """
    if not fichier_excel.exists():
        raise FileNotFoundError(f"Fichier mots-clés introuvable : {fichier_excel}")

    if fichier_excel.suffix.lower() == ".csv":
        df = pd.read_csv(fichier_excel, dtype=str, keep_default_na=False)
    else:
        df = pd.read_excel(fichier_excel, dtype=str)

    if colonne not in df.columns:
        raise ValueError(
            f"Colonne '{colonne}' absente. Colonnes disponibles : {list(df.columns)}"
        )

    # Correctif : forcer en str, nettoyer, dédupliquer
    mots_cles = [
        str(v).strip()
        for v in df[colonne].dropna().tolist()
        if str(v).strip()
    ]
    # Supprimer doublons en préservant l'ordre
    vus = set()
    mots_cles_uniques = []
    for m in mots_cles:
        cle = m.lower()
        if cle not in vus:
            vus.add(cle)
            mots_cles_uniques.append(m)

    if logger:
        logger.info("Mots-clés chargés : %d (uniques)", len(mots_cles_uniques))
        if len(mots_cles) != len(mots_cles_uniques):
            logger.info(
                "Doublons supprimés : %d", len(mots_cles) - len(mots_cles_uniques)
            )

    return mots_cles_uniques


# ---------------------------------------------------------------------------
# Outils de traitement
# ---------------------------------------------------------------------------

def normaliser(texte: str) -> str:
    """Normalise le texte pour une comparaison robuste (casse, accents, espaces)."""
    import unicodedata
    texte = unicodedata.normalize("NFKD", texte)
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return " ".join(texte.lower().split())


def hash_zone(pix: fitz.Pixmap) -> str:
    """Calcule un hash SHA-256 du contenu visuel d'une carte (déduplication)."""
    return hashlib.sha256(pix.tobytes("png")).hexdigest()


def trouver_correspondances(texte: str, mots_cles: list[str]) -> list[str]:
    """Retourne la liste des mots-clés présents dans le texte (recherche normalisée)."""
    texte_norm = normaliser(texte)
    trouves = []
    for mot in mots_cles:
        if normaliser(mot) in texte_norm:
            trouves.append(mot)
    return trouves


def anonymiser_extrait(extrait: str, longueur_max: int = 80) -> str:
    """Tronque l'extrait pour l'audit sans divulguer trop d'informations personnelles."""
    extrait = extrait.replace("\n", " ").strip()
    if len(extrait) > longueur_max:
        extrait = extrait[:longueur_max] + "…"
    return extrait


# ---------------------------------------------------------------------------
# Coeur du tri
# ---------------------------------------------------------------------------

def traiter_pdf(
    chemin_pdf: Path,
    mots_cles: list[str],
    pdf_sortie: fitz.Document,
    rapport: RapportTri,
    cartes_par_page: int,
    dpi: int,
    hashs_vus: set[str],
    logger: logging.Logger,
) -> None:
    """Traite un PDF : découpe chaque page en cartes, extrait celles qui matchent."""
    try:
        pdf = fitz.open(chemin_pdf)
    except Exception as exc:
        rapport.nb_erreurs += 1
        rapport.erreurs.append(f"{chemin_pdf.name} : {exc}")
        logger.error("Impossible d'ouvrir %s : %s", chemin_pdf.name, exc)
        return

    try:
        for page_num in range(len(pdf)):
            page = pdf[page_num]
            largeur, hauteur = page.rect.width, page.rect.height
            hauteur_carte = hauteur / cartes_par_page
            rapport.nb_pages_traitees += 1

            for i in range(cartes_par_page):
                rapport.nb_cartes_analysees += 1
                y1 = i * hauteur_carte
                y2 = (i + 1) * hauteur_carte
                zone = fitz.Rect(0, y1, largeur, y2)

                texte_carte = page.get_text("text", clip=zone)
                trouves = trouver_correspondances(texte_carte, mots_cles)

                if not trouves:
                    continue

                pix = page.get_pixmap(clip=zone, dpi=dpi)
                h = hash_zone(pix)

                if h in hashs_vus:
                    rapport.nb_doublons_ignores += 1
                    logger.debug(
                        "Doublon ignoré : %s page %d carte %d",
                        chemin_pdf.name, page_num + 1, i + 1,
                    )
                    continue
                hashs_vus.add(h)

                # Insertion dans le PDF de sortie
                img_pdf = fitz.open()
                img_page = img_pdf.new_page(width=zone.width, height=zone.height)
                img_page.insert_image(img_page.rect, pixmap=pix)
                pdf_sortie.insert_pdf(img_pdf)
                img_pdf.close()

                # Enregistrement dans le rapport
                match = Match(
                    fichier_source=chemin_pdf.name,
                    page=page_num + 1,
                    index_carte=i + 1,
                    mots_cles_trouves=trouves,
                    extrait_texte=anonymiser_extrait(texte_carte),
                    hash_contenu=h[:16],
                )
                rapport.correspondances.append(match)
                rapport.nb_correspondances += 1
                for m in trouves:
                    rapport.frequence_mots_cles[m] = (
                        rapport.frequence_mots_cles.get(m, 0) + 1
                    )
    finally:
        pdf.close()


def executer_tri(
    dossier_pdfs: Path,
    fichier_mots_cles: Path,
    dossier_sortie: Path,
    nom_sortie: str = "cartes_triees",
    cartes_par_page: int = 5,
    dpi: int = 300,
    colonne_mots_cles: str = "mot_cle",
    operateur: str = "",
    verbeux: bool = False,
) -> RapportTri:
    """Point d'entrée principal : exécute le tri complet et génère le rapport."""
    dossier_sortie.mkdir(parents=True, exist_ok=True)
    logger = configurer_logger(dossier_sortie, verbeux=verbeux)

    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    chemin_pdf_sortie = dossier_sortie / f"{nom_sortie}_{horodatage}.pdf"
    chemin_rapport_xlsx = dossier_sortie / f"rapport_{horodatage}.xlsx"
    chemin_rapport_json = dossier_sortie / f"rapport_{horodatage}.json"

    logger.info("=" * 70)
    logger.info("DÉMARRAGE DU TRI DES CARTES")
    logger.info("Opérateur     : %s", operateur or os.environ.get("USER", "inconnu"))
    logger.info("Dossier PDFs  : %s", dossier_pdfs)
    logger.info("Mots-clés     : %s", fichier_mots_cles)
    logger.info("Sortie        : %s", chemin_pdf_sortie)
    logger.info("=" * 70)

    mots_cles = charger_mots_cles(fichier_mots_cles, colonne_mots_cles, logger)
    if not mots_cles:
        raise ValueError("Aucun mot-clé exploitable n'a été chargé.")

    liste_pdfs = sorted(dossier_pdfs.glob("*.pdf"))
    if not liste_pdfs:
        raise FileNotFoundError(f"Aucun PDF trouvé dans : {dossier_pdfs}")

    logger.info("PDFs à traiter : %d", len(liste_pdfs))

    rapport = RapportTri(
        date_execution=datetime.now().isoformat(timespec="seconds"),
        operateur=operateur or os.environ.get("USER", "inconnu"),
        dossier_source=str(dossier_pdfs),
        fichier_mots_cles=str(fichier_mots_cles),
        fichier_sortie=str(chemin_pdf_sortie),
        mots_cles_utilises=mots_cles,
    )

    pdf_sortie = fitz.open()
    hashs_vus: set[str] = set()

    for chemin_pdf in tqdm(liste_pdfs, desc="Traitement des PDF", unit="pdf"):
        logger.info("→ %s", chemin_pdf.name)
        traiter_pdf(
            chemin_pdf=chemin_pdf,
            mots_cles=mots_cles,
            pdf_sortie=pdf_sortie,
            rapport=rapport,
            cartes_par_page=cartes_par_page,
            dpi=dpi,
            hashs_vus=hashs_vus,
            logger=logger,
        )
        rapport.nb_fichiers_traites += 1

    # Sauvegarde du PDF
    if len(pdf_sortie) > 0:
        pdf_sortie.save(chemin_pdf_sortie)
        logger.info("PDF trié enregistré : %s", chemin_pdf_sortie)
    else:
        logger.warning("Aucune correspondance : pas de PDF de sortie généré.")
    pdf_sortie.close()

    # Rapport Excel + JSON
    exporter_rapport(rapport, chemin_rapport_xlsx, chemin_rapport_json, logger)

    # Récapitulatif
    logger.info("=" * 70)
    logger.info("RÉCAPITULATIF")
    logger.info("Fichiers traités    : %d", rapport.nb_fichiers_traites)
    logger.info("Pages analysées     : %d", rapport.nb_pages_traitees)
    logger.info("Cartes analysées    : %d", rapport.nb_cartes_analysees)
    logger.info("Correspondances     : %d", rapport.nb_correspondances)
    logger.info("Doublons ignorés    : %d", rapport.nb_doublons_ignores)
    logger.info("Erreurs             : %d", rapport.nb_erreurs)
    logger.info("=" * 70)

    return rapport


# ---------------------------------------------------------------------------
# Export des rapports
# ---------------------------------------------------------------------------

def exporter_rapport(
    rapport: RapportTri,
    chemin_xlsx: Path,
    chemin_json: Path,
    logger: logging.Logger,
) -> None:
    """Exporte un rapport Excel multi-feuilles + un JSON pour audit automatisé."""

    # Feuille 1 : résumé
    resume = pd.DataFrame([{
        "Date d'exécution": rapport.date_execution,
        "Opérateur": rapport.operateur,
        "Dossier source": rapport.dossier_source,
        "Fichier mots-clés": rapport.fichier_mots_cles,
        "Fichier de sortie": rapport.fichier_sortie,
        "Fichiers traités": rapport.nb_fichiers_traites,
        "Pages analysées": rapport.nb_pages_traitees,
        "Cartes analysées": rapport.nb_cartes_analysees,
        "Correspondances": rapport.nb_correspondances,
        "Doublons ignorés": rapport.nb_doublons_ignores,
        "Erreurs": rapport.nb_erreurs,
    }]).T.reset_index()
    resume.columns = ["Indicateur", "Valeur"]

    # Feuille 2 : correspondances détaillées
    df_matches = pd.DataFrame([
        {
            "Fichier source": m.fichier_source,
            "Page": m.page,
            "Carte n°": m.index_carte,
            "Mots-clés trouvés": ", ".join(m.mots_cles_trouves),
            "Extrait (anonymisé)": m.extrait_texte,
            "Empreinte": m.hash_contenu,
        }
        for m in rapport.correspondances
    ])

    # Feuille 3 : fréquence des mots-clés
    df_freq = pd.DataFrame(
        sorted(rapport.frequence_mots_cles.items(), key=lambda x: -x[1]),
        columns=["Mot-clé", "Occurrences"],
    )

    # Feuille 4 : mots-clés non trouvés (contrôle qualité)
    trouves = set(rapport.frequence_mots_cles.keys())
    non_trouves = [m for m in rapport.mots_cles_utilises if m not in trouves]
    df_absents = pd.DataFrame({"Mots-clés sans correspondance": non_trouves})

    # Feuille 5 : erreurs
    df_erreurs = pd.DataFrame({"Erreurs rencontrées": rapport.erreurs})

    with pd.ExcelWriter(chemin_xlsx, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Résumé", index=False)
        df_matches.to_excel(writer, sheet_name="Correspondances", index=False)
        df_freq.to_excel(writer, sheet_name="Fréquence mots-clés", index=False)
        df_absents.to_excel(writer, sheet_name="Non trouvés", index=False)
        df_erreurs.to_excel(writer, sheet_name="Erreurs", index=False)

    logger.info("Rapport Excel : %s", chemin_xlsx)

    # Export JSON pour intégration systèmes tiers (ex. tableaux de bord UNESCO)
    donnees_json = asdict(rapport)
    with open(chemin_json, "w", encoding="utf-8") as f:
        json.dump(donnees_json, f, ensure_ascii=False, indent=2)
    logger.info("Rapport JSON  : %s", chemin_json)


# ---------------------------------------------------------------------------
# Interface ligne de commande
# ---------------------------------------------------------------------------

def construire_parseur() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="tri_cartes",
        description=(
            "Trie et extrait automatiquement des cartes de bénéficiaires "
            "depuis des documents PDF à partir d'une liste de mots-clés. "
            "Génère un PDF trié + rapport Excel/JSON + journal d'audit."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples d'utilisation :
  python tri_cartes.py --pdfs LISTES_CARTES --mots noms.xlsx
  python tri_cartes.py --pdfs ./pdfs --mots ids.csv --cartes-par-page 4 --dpi 200
  python tri_cartes.py --pdfs ./pdfs --mots noms.xlsx --operateur "A. HAIDARA"
""",
    )
    p.add_argument("--pdfs", required=True, type=Path,
                   help="Dossier contenant les fichiers PDF à analyser.")
    p.add_argument("--mots", required=True, type=Path,
                   help="Fichier Excel ou CSV contenant les mots-clés.")
    p.add_argument("--sortie", type=Path, default=Path("sortie"),
                   help="Dossier où écrire PDF, rapports et journal (défaut : ./sortie)")
    p.add_argument("--nom-sortie", default="cartes_triees",
                   help="Préfixe du PDF de sortie (défaut : cartes_triees)")
    p.add_argument("--colonne", default="mot_cle",
                   help="Nom de la colonne des mots-clés (défaut : mot_cle)")
    p.add_argument("--cartes-par-page", type=int, default=5,
                   help="Nombre de cartes par page (défaut : 5)")
    p.add_argument("--dpi", type=int, default=300,
                   help="Résolution des cartes extraites (défaut : 300)")
    p.add_argument("--operateur", default="",
                   help="Nom de l'opérateur (pour la traçabilité de l'audit).")
    p.add_argument("-v", "--verbeux", action="store_true",
                   help="Journalisation détaillée.")
    return p


def main(argv: Iterable[str] | None = None) -> int:
    args = construire_parseur().parse_args(argv)
    try:
        executer_tri(
            dossier_pdfs=args.pdfs,
            fichier_mots_cles=args.mots,
            dossier_sortie=args.sortie,
            nom_sortie=args.nom_sortie,
            cartes_par_page=args.cartes_par_page,
            dpi=args.dpi,
            colonne_mots_cles=args.colonne,
            operateur=args.operateur,
            verbeux=args.verbeux,
        )
        return 0
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERREUR : {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrompu par l'utilisateur.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
