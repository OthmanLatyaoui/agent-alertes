# Affiche le dashboard via matplotlib

import polars as pl
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# On met un style sombre sympa pour le dashboard
sns.set_theme(style="darkgrid")

print("1/3 - Calcul des stats avec Polars (ca evite de faire crasher le PC)...")
df = pl.scan_parquet("dataset_enrichi_alertes.parquet")

# --- REQUETE 1 : Evolution de la canicule par annee ---
df_canicule = (
    df.filter(pl.col("ALERTE_CANICULE") == 1)
    .group_by("ANNEE")
    .len()
    .sort("ANNEE")
    .collect()
    .to_pandas() # On passe a pandas uniquement pour le graphique
)

# --- REQUETE 2 : Repartition des pires alertes ---
alertes_cols = ["ALERTE_CANICULE", "ALERTE_GRAND_FROID", "ALERTE_GEL_TARDIF", 
                "ALERTE_PLUIE_EXTREME", "ALERTE_SECHERESSE_SOL"]
df_alertes = (
    df.select([pl.col(c).sum() for c in alertes_cols])
    .collect()
    .to_pandas()
    .melt(var_name="Type", value_name="Total")
)
# On netoye le nom pour que ca soit joli sur le graph
df_alertes["Type"] = df_alertes["Type"].str.replace("ALERTE_", "").str.replace("_", " ")

# --- REQUETE 3 : Saisonnalite (Gel vs Canicule par mois) ---
df_saison = (
    df.group_by("MOIS")
    .agg([
        pl.col("ALERTE_CANICULE").sum().alias("Canicule"),
        pl.col("ALERTE_GEL_TARDIF").sum().alias("Gel_Tardif")
    ])
    .sort("MOIS")
    .collect()
    .to_pandas()
)

# --- REQUETE 4 : Gravite des evenements (Niveau vigilance) ---
df_vigilance = (
    df.filter(pl.col("NIVEAU_VIGILANCE_METEO") > 0) # On ignore les jours normaux (0)
    .group_by("NIVEAU_VIGILANCE_METEO")
    .len()
    .sort("NIVEAU_VIGILANCE_METEO")
    .collect()
    .to_pandas()
)

print("2/3 - Creation de la figure Matplotlib...")
# On creer une grande fenetre avec 4 cases (2 lignes, 2 colonnes)
fig, axes = plt.subplots(2, 2, figsize=(16, 10))
fig.suptitle("DASHBOARD : Analyse des Extrêmes Climatiques (1990 - 2026)", fontsize=18, fontweight='bold')

# Case en haut a gauche : La courbe des canicules
sns.lineplot(data=df_canicule, x="ANNEE", y="len", ax=axes[0, 0], color="crimson", linewidth=2.5, marker="o")
axes[0, 0].set_title("1. Explosion des épisodes de Canicule")
axes[0, 0].set_ylabel("Nombre de déclenchements")
axes[0, 0].set_xlabel("Année")

# Case en haut a droite : Le top des alertes
sns.barplot(data=df_alertes.sort_values("Total", ascending=False), y="Type", x="Total", ax=axes[0, 1], palette="rocket")
axes[0, 1].set_title("2. Risques majeurs historiques")
axes[0, 1].set_xlabel("Occurrences totales")
axes[0, 1].set_ylabel("")

# Case en bas a gauche : La saisonnalité
width = 0.35
axes[1, 0].bar(df_saison["MOIS"] - width/2, df_saison["Gel_Tardif"], width, label='Gel Tardif', color='dodgerblue')
axes[1, 0].bar(df_saison["MOIS"] + width/2, df_saison["Canicule"], width, label='Canicule', color='darkorange')
axes[1, 0].set_title("3. Saisonnalité des risques agricoles/sanitaires")
axes[1, 0].set_xticks(range(1, 13))
axes[1, 0].set_xlabel("Mois de l'année")
axes[1, 0].set_ylabel("Occurrences")
axes[1, 0].legend()

# Case en bas a droite : Repartition des jours critiques
axes[1, 1].pie(df_vigilance["len"], labels=["Vigilance " + str(x) for x in df_vigilance["NIVEAU_VIGILANCE_METEO"]], 
               autopct='%1.1f%%', colors=["gold", "darkorange", "red"], startangle=140)
axes[1, 1].set_title("4. Gravité lors des jours critiques (Niveau > 0)")

# Ajustement pour pas que les textes se chevauchent
plt.tight_layout()

print("3/3 - Affichage du Dashboard !")
plt.show()