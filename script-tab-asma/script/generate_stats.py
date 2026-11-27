# Tente de calculer les valeurs manquantes, minimums, maximums et moyennes, puis de les enregistrer dans dataset_stats.json.

import polars as pl
import json

df = pl.scan_parquet("dataset_enrichi_alertes.parquet")
colonnes = df.collect_schema().names()

print("1/2 - Calcul du nombre total de lignes...")
total_lignes = df.select(pl.len()).collect().item()

print(f"2/2 - Calcul des statistiques pour les {len(colonnes)} colonnes (cela peut prendre 1 à 2 minutes)...")
# Préparation des calculs pour chaque colonne
calculs = []
for col in colonnes:
    calculs.extend([
        pl.col(col).null_count().alias(f"{col}_nulls"),
        pl.col(col).min().alias(f"{col}_min"),
        pl.col(col).max().alias(f"{col}_max"),
        pl.col(col).mean().alias(f"{col}_mean")
    ])

# Exécution de tous les calculs en une seule fois
stats_brutes = df.select(calculs).collect()
ligne_resultats = stats_brutes.row(0, named=True)

# Formatage de la structure JSON
stats_json = {
    "dataset_info": {
        "total_lignes": total_lignes,
        "nombre_colonnes": len(colonnes)
    },
    "colonnes": {}
}

schema = df.collect_schema()

for col in colonnes:
    nulls = ligne_resultats[f"{col}_nulls"]
    remplissage_pct = 100 * (1 - (nulls / total_lignes))
    
    stats_json["colonnes"][col] = {
        "type": str(schema[col]),
        "valeurs_nulles": nulls,
        "pourcentage_remplissage": round(remplissage_pct, 2),
        "min": ligne_resultats[f"{col}_min"],
        "max": ligne_resultats[f"{col}_max"],
        "moyenne": ligne_resultats[f"{col}_mean"]
    }

# Sauvegarde dans le fichier
with open("dataset_stats.json", "w", encoding="utf-8") as f:
    json.dump(stats_json, f, indent=4, allow_nan=True)

print("\nTerminé ! Le fichier 'dataset_stats.json' a été créé.")