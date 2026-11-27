"""Exporte un aperçu d'un CSV compressé et l'ouvre dans Excel sous Windows."""

import argparse
import os
from pathlib import Path

import pandas as pd


def main():
    dossier_source = Path(__file__).resolve().parent
    fichier_defaut = (
        dossier_source.parent / "data" / "fichiers csv" / "data" / "QUOT_SIM2_2010.csv.gz"
    )

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fichier", nargs="?", type=Path, default=fichier_defaut)
    args = parser.parse_args()
    fichier = args.fichier

    if not fichier.is_file():
        parser.error(f"Fichier introuvable : {fichier}")
    if not fichier.name.lower().endswith(".csv.gz"):
        parser.error("Indique un fichier .csv.gz.")

    # Lis uniquement les X premières lignes, avec toutes les colonnes.
    apercu = pd.read_csv(fichier, sep=";", nrows=5000)
    nom_csv = fichier.name[:-len(".csv.gz")]
    sortie = dossier_source / f"{nom_csv}_apercu.xlsx"

    try:
        apercu.to_excel(sortie, index=False, engine="openpyxl")
    except PermissionError:
        parser.exit(1, f"Impossible d'écrire {sortie}. Si le classeur est ouvert, ferme-le et relance.\n")

    print(f"Aperçu créé : {sortie}")
    if os.name == "nt":
        try:
            os.startfile(sortie)
        except OSError:
            print("Ouvre le classeur dans Excel depuis l'explorateur de fichiers.")


if __name__ == "__main__":
    main()
