# Lit les fichiers .csv.gz avec Polars et les rassemble dans dataset_complet.parquet. 
# Il charge un fichier annuel entier à la fois.


import polars as pl
import pyarrow.parquet as pq
import glob
from tqdm import tqdm

# 1. Définir le chemin vers les fichiers compressés .csv.gz
chemin = r"C:\Users\tbyil\OneDrive\Bureau\dataset\*.csv.gz"
fichiers = glob.glob(chemin)

if not fichiers:
    print(f"Erreur : Aucun fichier trouvé dans le dossier {chemin}.")
else:
    writer = None

    # 2. Boucler sur chaque fichier .csv.gz avec la barre de progression
    for fichier in tqdm(fichiers, desc="Fusion et compression"):
        
        # Le separator=";" permet à Polars de diviser correctement les colonnes
        df = pl.read_csv(fichier, separator=";")
        table_arrow = df.to_arrow()
        
        # Création du fichier Parquet à la première itération
        if writer is None:
            writer = pq.ParquetWriter("dataset_complet.parquet", table_arrow.schema)
        
        # Ajout des données au fichier Parquet
        writer.write_table(table_arrow)

    # 3. Sauvegarder et fermer le fichier
    if writer:
        writer.close()

    print("\nFusion et compression terminées avec succès !")