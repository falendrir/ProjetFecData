import pandas as pd
from charset_normalizer import detect
import csv
from decimal import Decimal
import duckdb
from pathlib import Path


CONFIDENCE_THRESHOLD = 0.7

# Chemin absolu : la base est trouvée quel que soit le dossier de lancement
DB_PATH = Path(__file__).parent / "fec.duckdb"

#Fonction de détection de l'encodage du fichier pour s'adapter aux différents formats
def find_encoding(fec_path):
    with open(fec_path, "rb") as f:
        raw = f.read()
    result = detect(raw)
    return result


#Fonction de détection du séparateur entre tab, pip, point virgule ou virgule
def find_separateur(fec_path, encoding):
    with open(fec_path, newline="", encoding=encoding) as f:
        sample = f.read(4096)  # un échantillon suffit, pas besoin de tout le fichier

    sniffer = csv.Sniffer()
    dialect = sniffer.sniff(sample, delimiters="\t|;,")  # tu restreins aux séparateurs plausibles pour un FEC
    return dialect.delimiter


def import_fec(fec_path):
    encoding = find_encoding(fec_path)
    if encoding["confidence"] < CONFIDENCE_THRESHOLD:
        raise ValueError("La recherche de l'encodage ne s'est pas faite de manière fiable, veuillez vérifier votre fichier")

    try:
        sep = find_separateur(fec_path, encoding["encoding"])
    except csv.Error as e:
        raise ValueError(f"Impossible de déterminer le séparateur pour {fec_path}") from e

    df = pd.read_csv(fec_path, sep=sep, dtype=str, encoding=encoding["encoding"])
    return df


def convert_date_float(fec_file):
    fec_file = fec_file.copy()
    # Conversion des colonnes débit et crédit en nombre décimale puis suppression des NaN si besoin
    fec_file["Debit"] = fec_file["Debit"].str.replace(",", ".").fillna("0").map(Decimal)
    fec_file["Credit"] = fec_file["Credit"].str.replace(",", ".").fillna("0").map(Decimal)

    #Conversion des colonnes EcritureDate et PieceDate au format date
    fec_file['EcritureDate'] = pd.to_datetime(fec_file['EcritureDate'], format="%Y%m%d")
    fec_file['PieceDate'] = pd.to_datetime(fec_file['PieceDate'], format="%Y%m%d")

    return fec_file


def controle_debit_credit(fec_file):
    fec_file = fec_file.copy()

    #Test avec la somme des colonnes débit et crédit par numéro d'écriture pour vérifier le fichier
    fec_grouped_ecriture_num = fec_file.groupby("EcritureNum")
    equilibre = fec_grouped_ecriture_num["Debit"].agg("sum") == fec_grouped_ecriture_num["Credit"].agg("sum")
    if equilibre.all():
        print("Le fichier est équilibré")
    else:
        sommes = fec_file.groupby("EcritureNum")[["Debit", "Credit"]].sum()
        ecart = sommes["Debit"] != sommes["Credit"]

        desequilibrees = sommes[ecart]
        raise ValueError(
            f"{len(desequilibrees)} écritures déséquilibrées sur {len(sommes)} :\n"
            f"{desequilibrees.head(20).to_string()}"
        )

    return fec_file


def transform_fec_sql(fec_file, nom_fichier=""):
    con = duckdb.connect(str(DB_PATH))

    requetes = [
        """
        CREATE OR REPLACE TABLE raw_fec AS
        SELECT * FROM fec_file
        """,
        """
        ALTER TABLE raw_fec
        ADD COLUMN Solde DOUBLE DEFAULT 0
        """,
        """
        UPDATE raw_fec 
        SET Solde = Debit - Credit
        """,
        """
        CREATE OR REPLACE  TABLE pcg AS
        SELECT 
          DISTINCT CompteNum,
          Comptelib,
          CASE
            WHEN LEFT(CompteNum, 1) IN ('1', '2', '3', '4', '5') THEN 'Bilan'
            WHEN LEFT(CompteNum, 1) IN ('6', '7') THEN 'Compte de résultat'
            ELSE 'Autre'
          END AS TypeCompte
        FROM raw_fec
        ORDER BY CompteNum;
        """,
        """
        CREATE OR REPLACE VIEW Balance AS
        SELECT 
          CompteNum,
          ROUND(SUM(Debit), 2) AS Debit,
          ROUND(SUM(CREDIT), 2) AS Credit,
          ROUND(SUM(Solde), 2) AS Solde,
        FROM raw_fec
        LEFT JOIN pcg
        USING (CompteNum)
        GROUP BY CompteNum
        ORDER BY CompteNum;
        """,
        """
        CREATE OR REPLACE VIEW GrandLivreCdr AS
        SELECT 
          CompteNum,
          raw_fec.CompteLib,
          Debit,
          Credit,
          Solde
        FROM raw_fec
        LEFT JOIN pcg
        USING (CompteNum)
        WHERE pcg.TypeCompte = 'Compte de résultat'
        ORDER BY CompteNum
        """,
        """
        CREATE OR REPLACE VIEW Bilan AS
        SELECT 
          CompteNum,
          Debit,
          Credit,
          Solde
        FROM Balance
        LEFT JOIN pcg
        USING (CompteNum)
        WHERE pcg.TypeCompte = 'Bilan'
        ORDER BY CompteNum
        """,
        """
        CREATE OR REPLACE VIEW Charges AS
        SELECT CompteNum, Solde AS Charges
        FROM Balance
        WHERE LEFT(CompteNum, 1) = '6';
        """,
        """
        CREATE OR REPLACE VIEW Produits AS
        SELECT 
            CompteNum, 
            ROUND(Solde * (-1), 2) AS Produits
        FROM Balance
        WHERE LEFT(CompteNum, 1) = '7';
        """,
        """
        CREATE OR REPLACE TABLE ResultatMensuel AS
        WITH produits AS (
            SELECT date_trunc('month', EcritureDate) AS Mois,
                   ROUND(SUM(Solde)*(-1), 2) AS Total
            FROM raw_fec
            WHERE LEFT(CompteNum, 1) = '7'
            GROUP BY Mois
        ),
        charges AS (
            SELECT date_trunc('month', EcritureDate) AS Mois,
                   ROUND(SUM(Solde), 2) AS Total
            FROM raw_fec
            WHERE LEFT(CompteNum, 1) = '6'
            GROUP BY Mois
        )
        SELECT
            COALESCE(p.Mois, c.Mois) AS Mois,
            COALESCE(p.Total, 0) AS Produits,
            COALESCE(c.Total, 0) AS Charges,
            ROUND(COALESCE(p.Total, 0) - COALESCE(c.Total, 0), 2) AS Resultat
        FROM produits p
        FULL JOIN charges c ON p.Mois = c.Mois
        ORDER BY Mois;
        """
    ]

    for requete in requetes:
        con.execute(requete)

    # Fichier d'origine et date de chargement, affichés dans l'en-tête du dashboard
    con.execute("CREATE OR REPLACE TABLE Source AS SELECT ? AS Fichier, localtimestamp AS DateTransformation", [nom_fichier])

    con.close()

    return fec_file


def all_transform(fec_path, progress=lambda frac, msg="": None):
    progress(0.1, "Lecture du fichier...")
    fec_analyse = import_fec(fec_path)
    progress(0.4, "Conversion des dates et des nombres...")
    fec_convert = convert_date_float(fec_analyse)
    progress(0.6, "Contrôle des débits et crédits...")
    fec_controle = controle_debit_credit(fec_convert)
    progress(0.8, "Transformation en SQL...")
    fec_sql = transform_fec_sql(fec_controle, Path(fec_path).name)
    progress(1.0, "Terminé")
    return fec_sql