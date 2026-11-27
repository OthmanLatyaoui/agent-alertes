# Agent-Alertes

Projet transverse ING4 à l’ESIEE-IT, réalisé par Asma Icil, Ilies Tabyaoui et Othman Latyaoui.

L’objectif est d’estimer le risque de canicule à J+3 pour une zone donnée. À terme, une interface permettra de consulter les prévisions et d’afficher des messages d’alerte simplifiés et traduits.

## État du projet

- Les relevés météo historiques sont regroupés dans un fichier Parquet enrichi avec des indicateurs calculés par l’équipe, dont `ALERTE_CANICULE`.
- Des graphiques permettent d’explorer les alertes historiques et leur répartition.
- Une régression logistique a été entraînée et évaluée pour prédire la canicule à J+3 sur une première maille.
- Il reste à vérifier les étiquettes de canicule, à comparer la régression logistique à Random Forest et XGBoost, puis à intégrer les prédictions et les messages traduits dans l’interface.

## Installation

Depuis la racine du dépôt `agent-alertes`, dans PowerShell :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt pyarrow seaborn
```

Si ton environnement virtuel est déjà actif, lance seulement la commande d’installation des dépendances.

## Données

Les relevés de départ proviennent des [données SIM quotidiennes de Météo-France](https://www.data.gouv.fr/datasets/donnees-changement-climatique-sim-quotidienne).

| Emplacement | Contenu |
|---|---|
| `data/data brut/` | Archives météo d’origine (`.csv.gz`) |
| `data/exports/` | Extraits et aperçus pour consulter les données |
| `script-tab-asma/script/` | Scripts de regroupement, d’enrichissement et d’analyse |
| `script-tab-asma/dataset_enrichi_alertes.parquet` | Fichier enrichi à récupérer auprès de l’équipe et à placer ici pour exécuter les scripts |

Les dossiers `data/data brut/` et `data/exports/` ainsi que le Parquet enrichi restent en local et sont ignorés par Git. Après un clonage, recrée les dossiers de données selon tes besoins et récupère le Parquet auprès de l’équipe pour lancer les graphiques et la régression.

Dans le Parquet, `DATE_REELLE` donne la date et `LAMBX` et `LAMBY` identifient la maille. `TINF_H` et `TSUP_H` contiennent les températures minimale et maximale. `ALERTE_CANICULE` est l’indicateur issu de la règle de l’équipe. Il est distinct de la vigilance officielle de Météo-France.

## Consulter les graphiques

Pour ouvrir le graphique déjà généré depuis la racine du dépôt :

```powershell
Invoke-Item .\script-tab-asma\dashboard_alertes.png
```

Pour recalculer les graphiques à partir du Parquet :

```powershell
cd .\script-tab-asma
python .\script\dashboards.py
cd ..
```

Si Matplotlib affiche une erreur sur `init.tcl`, indique les chemins de Tcl/Tk dans le terminal. Exemple pour Python 3.13 installé dans le dossier utilisateur Windows :

```powershell
$env:TCL_LIBRARY = "$env:LOCALAPPDATA\Programs\Python\Python313\tcl\tcl8.6"
$env:TK_LIBRARY = "$env:LOCALAPPDATA\Programs\Python\Python313\tcl\tk8.6"
```

Relance ensuite le script dans le même terminal.

## Lancer la régression logistique

Depuis la racine du dépôt, avec l’environnement virtuel activé :

```powershell
python .\source\regression_logistique.py
```

Le script sélectionne la maille `(7960, 20810)`. Il associe les températures d’un jour à l’étiquette de canicule de la même maille exactement trois jours plus tard pour créer la cible `canicule_j3`.

Le modèle apprend sur les données disponibles avant 2020. La période évaluée dépend des dates du filtre `df_validation` dans le script. Les années 2021 à 2024 ont servi à choisir le seuil, puis les données disponibles de 2025 et 2026 ont servi au test final.
