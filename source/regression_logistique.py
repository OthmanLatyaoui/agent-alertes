from argparse import ArgumentParser
from pathlib import Path

import pandas as pd
import polars as pl
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# Le fichier Python est dans source/
# On remonte à la racine du projet agent-alertes.
racine = Path(__file__).resolve().parent.parent

fichier_par_defaut = (
    racine
    / "script-tab-asma"
    / "dataset_enrichi_alertes.parquet"
)

parser = ArgumentParser(description="Entraîner une régression logistique pour la canicule à J+3.")
parser.add_argument("--parquet", type=Path, default=fichier_par_defaut,
                    help="Chemin vers le Parquet enrichi contenant ALERTE_CANICULE.")
fichier = parser.parse_args().parquet
if not fichier.is_file():
    parser.error(f"Parquet introuvable : {fichier}. Indique son chemin avec --parquet.")

# Prépare la lecture du Parquet sans charger tout le tableau en mémoire.
donnees = pl.scan_parquet(fichier)

# Conserve une seule maille pour commencer.
donnees = donnees.filter(
    (pl.col("LAMBX") == 7960)
    & (pl.col("LAMBY") == 20810)
)

# Conserve les colonnes nécessaires à notre premier essai.
donnees = donnees.select([
    "DATE_REELLE",
    "TINF_H",
    "TSUP_H",
    "ALERTE_CANICULE",
])

# Trie les journées, exécute la lecture et crée un DataFrame Pandas.
df = donnees.sort("DATE_REELLE").collect().to_pandas()

# Convertit les dates en un format utilisable par Pandas.
df["DATE_REELLE"] = pd.to_datetime(df["DATE_REELLE"])

# Vérifie la période réellement présente.
print("\nPremière date :", df["DATE_REELLE"].min())
print("Dernière date :", df["DATE_REELLE"].max())

# Pour notre maille unique, chaque date doit apparaître une seule fois.
doublons = df["DATE_REELLE"].duplicated().sum()
print("Dates en double :", doublons)

# Affiche le nombre de lignes et de jours étiquetés canicule par année.
bilan_annuel = (
    df.groupby(df["DATE_REELLE"].dt.year)
    .agg(
        nombre_lignes=("ALERTE_CANICULE", "size"),
        jours_canicule=("ALERTE_CANICULE", "sum"),
    )
)

print("\nBilan par année :")
print(bilan_annuel.to_string())

# Construit le calendrier complet entre la première et la dernière date.
calendrier = pd.date_range(
    start=df["DATE_REELLE"].min(),
    end=df["DATE_REELLE"].max(),
    freq="D",
)

# Repère les dates du calendrier absentes de nos données.
dates_manquantes = calendrier.difference(df["DATE_REELLE"])

print("\nNombre de dates manquantes :", len(dates_manquantes))
print("Premières dates manquantes :", dates_manquantes[:10].tolist())

print(df.head(10).to_string(index=False))
print("\nNombre de lignes :", len(df))

# Compte combien de journées sont étiquetées 0 ou 1.
print("\nRépartition des étiquettes de canicule :")
print(df["ALERTE_CANICULE"].value_counts(dropna=False))

# 1. Pour chaque journée, calcule la date située trois jours après.
df["DATE_CIBLE"] = df["DATE_REELLE"] + pd.Timedelta(days=3)

# 2. Prépare un tableau associant chaque date à son étiquette.
etiquettes = df[["DATE_REELLE", "ALERTE_CANICULE"]].copy()

# Renomme les colonnes pour préparer l'association.
etiquettes = etiquettes.rename(columns={
    "DATE_REELLE": "DATE_CIBLE",
    "ALERTE_CANICULE": "canicule_j3",
})

# 3. Cherche l'étiquette correspondant à DATE_CIBLE.
df_ml = df.merge(
    etiquettes,
    on="DATE_CIBLE",
    how="left",
    validate="one_to_one",
)

# 4. Compte les journées dont la réponse à J+3 est inconnue.
print(
    "\nRéponses à J+3 manquantes :",
    df_ml["canicule_j3"].isna().sum(),
)

# 5. Pour ce premier essai, conserve les exemples complets.
nombre_avant = len(df_ml)

df_ml = df_ml.dropna(
    subset=["TINF_H", "TSUP_H", "canicule_j3"]
).copy()

# Les réponses sont maintenant des entiers : 0 ou 1.
df_ml["canicule_j3"] = df_ml["canicule_j3"].astype(int)

print("Lignes écartées :", nombre_avant - len(df_ml))
print("Exemples utilisables :", len(df_ml))

# 6. Affiche quelques exemples dont la réponse à J+3 est positive.
colonnes_affichage = [
    "DATE_REELLE",
    "TINF_H",
    "TSUP_H",
    "DATE_CIBLE",
    "canicule_j3",
]

print("\nExemples avec canicule à J+3 :")
print(
    df_ml.loc[df_ml["canicule_j3"] == 1, colonnes_affichage]
    .head(10)
    .to_string(index=False)
)

print("\nRépartition des réponses à J+3 :")
print(df_ml["canicule_j3"].value_counts())

# On sépare les périodes en tenant compte de la date de la réponse.
df_train = df_ml.loc[df_ml["DATE_CIBLE"] < pd.Timestamp("2020-01-01")]
df_validation = df_ml.loc[
    (df_ml["DATE_REELLE"] >= pd.Timestamp("2025-01-01"))
    & (df_ml["DATE_CIBLE"] < pd.Timestamp("2027-01-01"))
]

# X contient les températures du jour J, y la réponse du jour J+3.
variables = ["TINF_H", "TSUP_H"]
X_train = df_train[variables]
y_train = df_train["canicule_j3"]
X_validation = df_validation[variables]
y_validation = df_validation["canicule_j3"]

print(f"\nEntraînement : {len(y_train)} exemples, {(y_train == 1).sum()} canicules.")
print(f"Validation : {len(y_validation)} exemples, {(y_validation == 1).sum()} canicules.")

if set(y_train.unique()) != {0, 1}:
    raise ValueError("L'entraînement doit contenir les deux classes, 0 et 1.")
if set(y_validation.unique()) != {0, 1}:
    raise ValueError("Pour mesurer les résultats des deux classes, la validation doit contenir des 0 et des 1.")

# On garde le seuil de 0,50 comme référence et on essaie 0,70 avec la pondération.
versions = [
    ("Sans pondération", None, [0.50]),
    ("Avec pondération", "balanced", [0.50, 0.70]),
]
comparaison = []

for nom, poids, seuils in versions:
    # Avec "balanced", les journées de canicule pèsent davantage dans l'apprentissage.
    modele = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=1000, class_weight=poids),
    )
    modele.fit(X_train, y_train)
    # La deuxième colonne contient le score de la classe 1 (canicule).
    scores_canicule = modele.predict_proba(X_validation)[:, 1]

    for seuil in seuils:
        # On réutilise les mêmes scores et on alerte seulement au-dessus du seuil.
        predictions = (scores_canicule > seuil).astype(int)

        print(f"\nRésultats sur la validation — {nom}, seuil {seuil:.2f}")
        print(classification_report(
            y_validation,
            predictions,
            labels=[0, 1],
            target_names=["Sans canicule", "Canicule"],
            digits=3,
            zero_division=0,
        ))

        matrice = confusion_matrix(y_validation, predictions, labels=[0, 1])
        print("Matrice de confusion (lignes = réponses, colonnes = prédictions) :")
        print(matrice)

        comparaison.append({
            "Modèle": nom,
            "Seuil": f"{seuil:.2f}",
            "Jours détectés": matrice[1, 1],
            "Jours ratés": matrice[1, 0],
            "Fausses alertes": matrice[0, 1],
        })

print("\nComparaison des réglages sur la validation :")
print(pd.DataFrame(comparaison).to_string(index=False))

# Référence simple pour juger l'accuracy sur un jeu très déséquilibré.
accuracy_toujours_zero = (y_validation == 0).mean()
print(f"\nAccuracy si on prédit toujours 0 : {accuracy_toujours_zero:.2%} (rappel canicule : 0 %)")
