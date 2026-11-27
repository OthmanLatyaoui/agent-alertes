# Ajoute les dates exploitables, l’année, le mois, la saison et sept indicateurs d’alerte. Il produit dataset_enrichi_alertes.parquet.

import polars as pl
import pyarrow.parquet as pq
from tqdm import tqdm
import gc

print("1/3 - Recuperation des zones geographiques pour decouper le calcul...")
# On recupere juste la liste des coordonnees LAMBX uniques (tres rapide et leger)
df_init = pl.scan_parquet("dataset_complet.parquet")
zones_x = df_init.select("LAMBX").unique().collect()["LAMBX"].sort().to_list()

# On coupe la liste en paquets de 10 zones pour pas saturer la RAM
taille_paquet = 10
paquets_x = [zones_x[i:i + taille_paquet] for i in range(0, len(zones_x), taille_paquet)]

writer = None

print(f"2/3 - Traitement et ecriture par paquet ({len(paquets_x)} etapes)...")

# Boucle principale avec la barre de progression tqdm
for paquet in tqdm(paquets_x, desc="Enrichissement du dataset"):
    
    # On filtre direct sur le petit paquet de zones (charge presque rien en RAM)
    df = pl.scan_parquet("dataset_complet.parquet").filter(pl.col("LAMBX").is_in(paquet))

    # ---------------------------------------------------------
    # 1. GESTION DU TEMPS ET DES DATE
    # ---------------------------------------------------------
    # On converti 19900101 (Int) -> "1990-01-01" (Date)
    df = df.with_columns([
        pl.col("DATE").cast(pl.Utf8).str.to_date("%Y%m%d").alias("DATE_REELLE")
    ])

    # Extraction temporel
    df = df.with_columns([
        pl.col("DATE_REELLE").dt.year().alias("ANNEE"),
        pl.col("DATE_REELLE").dt.month().alias("MOIS"),
        pl.col("DATE_REELLE").dt.day().alias("JOUR")
    ])

    # Calcul des saisons (Hiver, Printemps, Eté, Automne)
    df = df.with_columns(
        pl.when(pl.col("MOIS").is_in([12, 1, 2])).then(pl.lit("Hiver"))
        .when(pl.col("MOIS").is_in([3, 4, 5])).then(pl.lit("Printemps"))
        .when(pl.col("MOIS").is_in([6, 7, 8])).then(pl.lit("Eté"))
        .otherwise(pl.lit("Automne")).alias("SAISON")
    )

    # ---------------------------------------------------------
    # 2. CREATIONS DES ALERTES JOURNALIERE (SEUILS GEOGRAPHIQUES)
    # ---------------------------------------------------------
    df = df.with_columns([
        # Definition dynamique des seuils selon la latitude (LAMBY)
        # Sud (LAMBY < 20000) : 35°C / 21°C
        # Centre (20000 <= LAMBY < 23500) : 33°C / 20°C
        # Nord (LAMBY >= 23500) : 31°C / 19°C
        pl.when(pl.col("LAMBY") < 20000)
          .then(pl.when((pl.col("TSUP_H") >= 35) & (pl.col("TINF_H") >= 21)).then(1).otherwise(0))
          .when(pl.col("LAMBY") < 23500)
          .then(pl.when((pl.col("TSUP_H") >= 33) & (pl.col("TINF_H") >= 20)).then(1).otherwise(0))
          .otherwise(pl.when((pl.col("TSUP_H") >= 31) & (pl.col("TINF_H") >= 19)).then(1).otherwise(0))
          .alias("chaleur_jour"),
        
        # Alerte Meteo & Hydrologique
        pl.when((pl.col("TINF_H") <= -5) & (pl.col("TSUP_H") <= 0)).then(1).otherwise(0).alias("ALERTE_GRAND_FROID"),
        pl.when((pl.col("TINF_H") < 0) & (pl.col("MOIS").is_in([4, 5]))).then(1).otherwise(0).alias("ALERTE_GEL_TARDIF"),
        pl.when(pl.col("PRELIQ") > 50.0).then(1).otherwise(0).alias("ALERTE_PLUIE_EXTREME"),
        pl.when(pl.col("PRENEI") > 15.0).then(1).otherwise(0).alias("ALERTE_NEIGE_FORTE"),
        pl.when(pl.col("SWI") < 0.2).then(1).otherwise(0).alias("ALERTE_SECHERESSE_SOL"),
        # Le seuil vent est passe a 15.0 (moyenne journaliere) pour detecter les vrais tempetes
        pl.when(pl.col("FF") > 15.0).then(1).otherwise(0).alias("ALERTE_VENT_VIOLENT")
    ])

    # ---------------------------------------------------------
    # 3. L'EPISODE CANICULAIRE (3 JOUR CONSECUTIF)
    # ---------------------------------------------------------
    # On tri d'abord par zone geo (LAMBX, LAMBY) puis par date (leger car petit paquet)
    df = df.sort(["LAMBX", "LAMBY", "DATE_REELLE"])

    # On calcul l'historique sur 3 jours pour la meme zone avec un shift
    df = df.with_columns(
        (
            pl.col("chaleur_jour") + 
            pl.col("chaleur_jour").shift(1) + 
            pl.col("chaleur_jour").shift(2)
        ).over(["LAMBX", "LAMBY"]).alias("somme_chaleur_3j")
    )

    # Si la somme est a 3, ca fait 3 jours et nuits d'affilé : C'est une vrai canicule
    df = df.with_columns(
        pl.when(pl.col("somme_chaleur_3j") == 3).then(1).otherwise(0).alias("ALERTE_CANICULE")
    )

    # ---------------------------------------------------------
    # 4. NIVEAUX DE VIGILANCE ET NETOYAGE
    # ---------------------------------------------------------
    # Calcul de la jauge global d'anomalies
    df = df.with_columns(
        (
            pl.col("ALERTE_CANICULE") +
            pl.col("ALERTE_GRAND_FROID") +
            pl.col("ALERTE_GEL_TARDIF") +
            pl.col("ALERTE_PLUIE_EXTREME") +
            pl.col("ALERTE_VENT_VIOLENT")
        ).alias("NIVEAU_VIGILANCE_METEO")
    )

    # On supprimes les colonnes intermediaire inutile
    df = df.drop(["chaleur_jour", "somme_chaleur_3j", "DATE"])

    # ---------------------------------------------------------
    # 5. EXECUTION DU PAQUET ET SAUVEGARDE PROGRESSIVE
    # ---------------------------------------------------------
    # On execute le calcul uniquement sur ce petit morceau
    df_paquet = df.collect()
    table_arrow = df_paquet.to_arrow()

    # Initialisation du fichier parquet au premier tour de boucle
    if writer is None:
        writer = pq.ParquetWriter("dataset_enrichi_alertes.parquet", table_arrow.schema)
    
    # On ecrit le morceau sur le disque
    writer.write_table(table_arrow)
    
    # On force le netoyage de la RAM avant de passer au paquet suivant
    del df_paquet, table_arrow
    gc.collect()

if writer:
    writer.close()

print("\n3/3 - Fini ! Le dataset_enrichi_alertes.parquet est ecrase et mis a jour avec les bonnes regles.")