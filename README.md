# ProjetFecData

Application Streamlit qui génère des fichiers FEC (Fichier des Écritures Comptables) fictifs, les charge dans une base DuckDB et les restitue sous forme de tableau de bord financier et d'états comptables.

Les sociétés, tiers et montants générés sont fictifs : les fichiers servent à tester ou à faire une démonstration, pas à une déclaration fiscale.

## Installation

Projet testé avec Python 3.13.

```bash
git clone https://github.com/falendrir/ProjetFecData.git
cd ProjetFecData
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Sous Windows, activez l'environnement avec `.venv\Scripts\activate`.

> **Version de Streamlit** : il faut Streamlit 1.49 ou plus récent. `requirements.txt` accepte à partir de la 1.46, mais les pages « Génération FEC » et « Fichiers générés » échouent avec les versions 1.46 à 1.48. Une installation neuve récupère une version récente ; sinon, lancez `pip install -U streamlit`.

## Lancement

```bash
streamlit run main.py
```

L'application s'ouvre sur <http://localhost:8501>.

## Utilisation

1. Sur la page **Génération FEC**, renseignez les paramètres et cliquez sur **Générer le FEC**.
2. Vérifiez l'aperçu, puis cliquez sur **Enregistrer et transformer** pour charger le fichier dans DuckDB. **Enregistrer dans uploads** écrit le fichier sans le charger.
3. Consultez les pages **dashboard** et **Etat**.

Le dépôt contient déjà une base d'exemple (`data/fec.duckdb`, exercice 2025) : les pages d'analyse s'affichent dès le premier lancement.

| Page | Contenu |
| --- | --- |
| Génération FEC | Paramètres de la société, de l'activité et des charges récurrentes, contrôle d'équilibre, aperçu et enregistrement |
| Fichiers générés | Liste des FEC enregistrés et suppression, avec confirmation |
| dashboard | Chiffre d'affaires, charges, résultat, marge, position de bilan, évolution mensuelle, structure des charges et soldes intermédiaires de gestion, par exercice ou par trimestre |
| Etat | Balance, grand livre des comptes de résultat (classes 6 et 7) et plan comptable |

À savoir :

- **Un seul FEC est chargé à la fois** : chaque transformation remplace les données précédentes.
- Le nom du fichier dépend du SIREN et de la date de clôture. Un nouveau FEC avec les mêmes valeurs écrase l'ancien.
- Supprimer un fichier dans « Fichiers générés » ne vide pas la base DuckDB.
- Une graine aléatoire non nulle reproduit le même fichier à paramètres identiques ; 0 donne un tirage différent à chaque fois.

## Format des fichiers générés

Les fichiers suivent la structure de l'article A47 A-1 du Livre des procédures fiscales :

- 18 colonnes dans l'ordre réglementaire ;
- dates au format `AAAAMMJJ`, virgule comme séparateur décimal ;
- encodage UTF-8, fins de ligne CRLF ;
- séparateur au choix : tabulation, `|` ou `;` ;
- nom `<SIREN>FEC<date de clôture>.txt`, par exemple `123456789FEC20251231.txt`.

Les écritures couvrent l'apport en capital, les achats et ventes avec TVA et leurs règlements, les loyers, les salaires et la dotation aux amortissements. Les colonnes de lettrage et de devise restent vides.

## Traitement des données

`all_transform` (`data/transform_data.py`) enchaîne quatre étapes :

1. lecture du fichier, avec détection de l'encodage et du séparateur ;
2. conversion des dates et des montants ;
3. contrôle débit = crédit pour chaque écriture, le chargement étant refusé en cas d'écart ;
4. création des tables et des vues dans `data/fec.duckdb`.

| Objet | Type | Contenu |
| --- | --- | --- |
| `raw_fec` | table | Lignes du FEC et colonne `Solde` (débit − crédit) |
| `pcg` | table | Comptes utilisés, classés en bilan ou compte de résultat |
| `ResultatMensuel` | table | Produits, charges et résultat par mois |
| `Source` | table | Nom du fichier chargé et date de transformation |
| `Balance` | vue | Débit, crédit et solde par compte |
| `GrandLivreCdr` | vue | Lignes des comptes de résultat |
| `Bilan` | vue | Balance des comptes de bilan |
| `Charges`, `Produits` | vues | Totaux par compte des classes 6 et 7 |

L'interface ne permet pas d'importer un FEC externe. La fonction peut être appelée depuis Python, à la racine du projet ; elle remplace alors les données de la base :

```python
from data.transform_data import all_transform

all_transform("chemin/vers/123456789FEC20251231.txt")
```

## Structure du projet

```text
├── main.py                  # Point d'entrée et navigation
├── pages/
│   ├── generation_fec.py    # Formulaire de génération
│   ├── fichiers_generes.py  # Gestion des fichiers enregistrés
│   ├── dashboard.py         # Tableau de bord financier
│   ├── etat.py              # Balance, grand livre, plan comptable
│   └── uploads/             # FEC générés (ignoré par Git)
├── data/
│   ├── fec_generator.py     # Génération des écritures
│   ├── transform_data.py    # Import, contrôle et chargement DuckDB
│   ├── indicateurs.py       # Calcul des indicateurs financiers
│   └── fec.duckdb           # Base de données
├── .streamlit/config.toml   # Thème
└── requirements.txt
```

`data/fec.duckdb` est suivi par Git : chaque transformation le modifie. Pour retrouver la version du dépôt, arrêtez l'application puis lancez `git restore data/fec.duckdb`.
