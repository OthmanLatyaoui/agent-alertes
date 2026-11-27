import argparse
import gzip
from pathlib import Path

import pandas as pd
from tqdm import tqdm

# Récupère les coordonnées de la maille depuis la commande.
parser = argparse.ArgumentParser(description="Extrait une maille météo de 2020 à 2026.")
parser.add_argument("lambx", type=int, help="Coordonnée LAMBX de la maille")
parser.add_argument("lamby", type=int, help="Coordonnée LAMBY de la maille")
args = parser.parse_args()

# Cherche les fichiers dans le dossier data situé à côté de ce main.py.
dossier = Path(__file__).resolve().parent / "data"
sortie = dossier / f"QUOT_SIM2_maille_{args.lambx}_{args.lamby}_2020_2026.csv.gz"
sortie_temporaire = sortie.with_suffix(".gz.tmp")

colonnes = [
    "DATE", "LAMBX", "LAMBY",
    "TINF_H", "TSUP_H", "T", "HU", "SSWI_10J",
]

# Garde les fichiers annuels disponibles dans la période.
fichiers = []
annees_manquantes = []

for annee in range(2020, 2027):
    fichier = dossier / f"QUOT_SIM2_{annee}.csv.gz"
    if fichier.is_file():
        fichiers.append((annee, fichier))
    else:
        annees_manquantes.append(annee)

if not fichiers:
    raise FileNotFoundError(f"Aucun fichier annuel de 2020 à 2026 trouvé dans {dossier}")

if annees_manquantes:
    print("Années absentes :", ", ".join(map(str, annees_manquantes)))

# Lit les données par blocs et écrit seulement les lignes de la maille.
# Le niveau de compression 1 accélère l'écriture du résultat.
lignes_extraites = 0

try:
    with gzip.open(
        sortie_temporaire, "wt", encoding="utf-8", newline="", compresslevel=1
    ) as flux:
        with tqdm(fichiers, desc="Extraction", unit="fichier") as progression:
            for annee, fichier in progression:
                progression.set_postfix(annee=annee, lignes=lignes_extraites)

                for bloc in pd.read_csv(
                    fichier, sep=";", usecols=colonnes, chunksize=100_000
                ):
                    masque = (bloc["LAMBX"] == args.lambx) & (bloc["LAMBY"] == args.lamby)
                    extrait = bloc.loc[masque, colonnes]

                    if not extrait.empty:
                        extrait.assign(année=annee).to_csv(
                            flux,
                            sep=";",
                            index=False,
                            header=(lignes_extraites == 0),
                        )
                        lignes_extraites += len(extrait)

                progression.set_postfix(annee=annee, lignes=lignes_extraites)

    if lignes_extraites == 0:
        raise ValueError("Aucune ligne trouvée pour cette maille. Vérifie LAMBX et LAMBY.")

    # Publie le fichier final une fois l'extraction terminée.
    sortie_temporaire.replace(sortie)
finally:
    sortie_temporaire.unlink(missing_ok=True)

print(f"{lignes_extraites} lignes extraites dans {sortie}")