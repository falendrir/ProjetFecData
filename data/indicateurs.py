"""Indicateurs financiers calculés depuis la table raw_fec de DuckDB.

Conventions : Solde = Debit - Credit, donc les produits (classe 7) et les
dettes ont un solde négatif ; les fonctions renvoient des montants signés
dans le sens de lecture habituel (produits et dettes en positif).
"""
from dataclasses import dataclass
from datetime import date


@dataclass
class LigneSIG:
    libelle: str
    comptes: str
    montant: float
    sous_total: bool = False
    final: bool = False


def table_existe(con, nom):
    return con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?", [nom]
    ).fetchone()[0] > 0


def exercice(con):
    """Première et dernière date d'écriture du FEC chargé."""
    debut, fin = con.execute("SELECT MIN(EcritureDate), MAX(EcritureDate) FROM raw_fec").fetchone()
    return debut.date(), fin.date()


def _ajouter_mois(jour, n):
    mois = jour.month - 1 + n
    return date(jour.year + mois // 12, mois % 12 + 1, 1)


def periodes(debut, fin):
    """{"Exercice": (debut, fin), "T1": (...), ...} : trimestres comptés depuis le début d'exercice."""
    resultat = {"Exercice": (debut, fin)}
    premier = date(debut.year, debut.month, 1)
    for i in range(4):
        d = _ajouter_mois(premier, 3 * i)
        if d > fin:
            break
        f = min(_ajouter_mois(premier, 3 * (i + 1)).toordinal() - 1, fin.toordinal())
        resultat[f"T{i + 1}"] = (max(d, debut), date.fromordinal(f))
    return resultat


def soldes_par_compte(con, debut, fin):
    """Solde de chaque compte sur les écritures datées entre debut et fin inclus."""
    return con.execute(
        """
        SELECT CompteNum, ANY_VALUE(CompteLib) AS CompteLib, SUM(Solde) AS Solde
        FROM raw_fec
        WHERE CAST(EcritureDate AS DATE) BETWEEN ? AND ?
        GROUP BY CompteNum
        ORDER BY CompteNum
        """,
        [debut, fin],
    ).df()


def somme(soldes, *prefixes):
    return float(soldes.loc[soldes["CompteNum"].str.startswith(prefixes), "Solde"].sum())


def indicateurs_cles(soldes):
    ca = -somme(soldes, "70")
    produits = -somme(soldes, "7")
    charges = somme(soldes, "6")
    resultat = produits - charges
    return {
        "ca": ca,
        "produits": produits,
        "charges": charges,
        "resultat": resultat,
        "marge": resultat / ca if ca else None,
    }


def position(soldes_cumules):
    """Postes de bilan à la date de fin de période (soldes cumulés depuis le début d'exercice)."""
    return [
        ("Trésorerie", "51, 53", somme(soldes_cumules, "51", "53"), "Disponibilités nettes"),
        ("Créances clients", "41", somme(soldes_cumules, "41"), "Factures non encaissées"),
        ("Dettes fournisseurs", "40", -somme(soldes_cumules, "40"), "Factures non réglées"),
        ("Dettes sociales", "42, 43", -somme(soldes_cumules, "42", "43"), "Salaires et cotisations à verser"),
        ("TVA à décaisser", "4457 − 4456", -somme(soldes_cumules, "4457") - somme(soldes_cumules, "4456"), "Collectée − déductible"),
    ]


def soldes_intermediaires(soldes):
    """Soldes intermédiaires de gestion simplifiés ; le dernier solde est toujours le résultat net."""
    lignes = []
    ventes = soldes[soldes["CompteNum"].str.startswith("70")].copy()
    ventes["Groupe"] = ventes["CompteNum"].str[:3]
    for groupe, comptes in ventes.groupby("Groupe"):
        lignes.append(LigneSIG(comptes["CompteLib"].iloc[0], groupe, -comptes["Solde"].sum()))

    ca = -somme(soldes, "70")
    externes = somme(soldes, "60", "61", "62")
    impots = somme(soldes, "63")
    personnel = somme(soldes, "64")
    dotations = somme(soldes, "68")
    autres_expl = -somme(soldes, "71", "72", "73", "74", "75", "78", "79") - somme(soldes, "65")
    financier = -somme(soldes, "76") - somme(soldes, "66")
    exceptionnel = -somme(soldes, "77") - somme(soldes, "67")
    impot_benefices = somme(soldes, "69")

    valeur_ajoutee = ca - externes
    ebe = valeur_ajoutee - impots - personnel
    resultat_exploitation = ebe - dotations + autres_expl
    resultat_net = resultat_exploitation + financier + exceptionnel - impot_benefices

    lignes += [
        LigneSIG("Chiffre d'affaires", "", ca, sous_total=True),
        LigneSIG("Achats et charges externes", "60, 61, 62", -externes),
        LigneSIG("Valeur ajoutée", "", valeur_ajoutee, sous_total=True),
    ]
    if impots:
        lignes.append(LigneSIG("Impôts et taxes", "63", -impots))
    lignes += [
        LigneSIG("Charges de personnel", "64", -personnel),
        LigneSIG("Excédent brut d'exploitation", "", ebe, sous_total=True),
        LigneSIG("Dotations aux amortissements et provisions", "68", -dotations),
    ]
    if autres_expl:
        lignes.append(LigneSIG("Autres produits et charges d'exploitation", "65, 71–75, 78", autres_expl))
    lignes.append(LigneSIG("Résultat d'exploitation", "", resultat_exploitation, sous_total=True))
    if financier:
        lignes.append(LigneSIG("Résultat financier", "66, 76", financier))
    if exceptionnel:
        lignes.append(LigneSIG("Résultat exceptionnel", "67, 77", exceptionnel))
    if impot_benefices:
        lignes.append(LigneSIG("Impôt sur les bénéfices", "69", -impot_benefices))
    lignes.append(LigneSIG("Résultat net", "", resultat_net, final=True))
    return lignes


def structure_charges(soldes, nb_postes=6):
    """Postes de charges triés par montant décroissant ; au-delà de nb_postes, regroupés."""
    charges = soldes[soldes["CompteNum"].str.startswith("6")].sort_values("Solde", ascending=False)
    charges = charges[charges["Solde"] != 0]
    postes = [(r.CompteNum, r.CompteLib, float(r.Solde)) for r in charges.head(nb_postes).itertuples()]
    reste = charges.iloc[nb_postes:]
    if len(reste):
        postes.append(("", f"Autres postes ({len(reste)})", float(reste["Solde"].sum())))
    return postes


def evolution_mensuelle(con, debut, fin):
    return con.execute(
        """
        SELECT date_trunc('month', EcritureDate) AS Mois,
               -SUM(CASE WHEN LEFT(CompteNum, 1) = '7' THEN Solde ELSE 0 END) AS Produits,
               SUM(CASE WHEN LEFT(CompteNum, 1) = '6' THEN Solde ELSE 0 END) AS Charges
        FROM raw_fec
        WHERE CAST(EcritureDate AS DATE) BETWEEN ? AND ?
        GROUP BY Mois
        ORDER BY Mois
        """,
        [debut, fin],
    ).df().assign(Resultat=lambda df: df["Produits"] - df["Charges"])


def informations_fichier(con):
    lignes, ecritures = con.execute("SELECT COUNT(*), COUNT(DISTINCT EcritureNum) FROM raw_fec").fetchone()
    desequilibrees = con.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT EcritureNum FROM raw_fec GROUP BY EcritureNum HAVING SUM(Debit) <> SUM(Credit)
        )
        """
    ).fetchone()[0]
    fichier, date_transformation = "", None
    if table_existe(con, "Source"):
        fichier, date_transformation = con.execute("SELECT Fichier, DateTransformation FROM Source").fetchone()
    return {
        "lignes": lignes,
        "ecritures": ecritures,
        "desequilibrees": desequilibrees,
        "fichier": fichier,
        "siren": fichier[:9] if fichier[:9].isdigit() else "",
        "date_transformation": date_transformation,
    }
