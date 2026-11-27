# Affiche dans le terminal les totaux d’alertes, leur répartition et les années comptant le plus de lignes en alerte canicule

import polars as pl

print("Lancement de l'analyse spatio-temporelle (Patientez quelques secondes)...")
df = pl.scan_parquet("dataset_enrichi_alertes.parquet")

# ---------------------------------------------------------
# 1. BILAN GLOBAL DES ALERTES
# ---------------------------------------------------------
print("\n--- 1. BILAN DES ALERTES (Nombre total d'occurrences par zone) ---")
alertes_stats = df.select([
    pl.col("ALERTE_CANICULE").sum(),
    pl.col("ALERTE_GRAND_FROID").sum(),
    pl.col("ALERTE_GEL_TARDIF").sum(),
    pl.col("ALERTE_PLUIE_EXTREME").sum(),
    pl.col("ALERTE_NEIGE_FORTE").sum(),
    pl.col("ALERTE_SECHERESSE_SOL").sum(),
    pl.col("ALERTE_VENT_VIOLENT").sum()
]).collect()

for col in alertes_stats.columns:
    nom_alerte = col.replace('ALERTE_', '').replace('_', ' ')
    valeur = alertes_stats[col][0]
    print(f"- {nom_alerte} : {valeur:,} déclenchements")

# ---------------------------------------------------------
# 2. REPARTITION DES NIVEAUX DE VIGILANCE
# ---------------------------------------------------------
print("\n--- 2. REPARTITION DU NIVEAU DE VIGILANCE ---")
# On regarde combien de jours étaient "normaux" (0) vs "extrêmes" (2, 3 ou plus)
vigilance = df.group_by("NIVEAU_VIGILANCE_METEO").len().sort("NIVEAU_VIGILANCE_METEO").collect()
print(vigilance)

# ---------------------------------------------------------
# 3. CLASSEMENT DES ANNEES LES PLUS CANICULAIRES
# ---------------------------------------------------------
print("\n--- 3. TOP 5 DES ANNEES AVEC LE PLUS DE CANICULE ---")
top_canicule = (
    df.filter(pl.col("ALERTE_CANICULE") == 1)
    .group_by("ANNEE")
    .len()
    .sort("len", descending=True)
    .head(5)
    .collect()
)
print(top_canicule)

# ---------------------------------------------------------
# 4. EXEMPLE DE SITUATION CRITIQUE
# ---------------------------------------------------------
print("\n--- 4. EXTRAIT : 5 JOURNEES AVEC MULTIPLES ALERTES (Vigilance >= 2) ---")
# On cherche des journées où il s'est passé au moins 2 choses extrêmes en même temps
exemple = df.filter(pl.col("NIVEAU_VIGILANCE_METEO") >= 2).head(5).collect()
print(exemple.select(["DATE_REELLE", "LAMBX", "LAMBY", "SAISON", "NIVEAU_VIGILANCE_METEO"]))