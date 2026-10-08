"""Génération de fichiers FEC (Fichier des Écritures Comptables) fictifs.

Les fichiers produits respectent la structure de l'article A47 A-1 du LPF :
18 colonnes dans l'ordre réglementaire, écritures équilibrées, dates au format
AAAAMMJJ et montants avec une virgule comme séparateur décimal.
"""
import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pandas as pd


# Dossier où sont enregistrés les FEC générés
DOSSIER_UPLOADS = Path(__file__).parent.parent / "pages" / "uploads"

COLONNES_FEC = [
    "JournalCode", "JournalLib", "EcritureNum", "EcritureDate", "CompteNum",
    "CompteLib", "CompAuxNum", "CompAuxLib", "PieceRef", "PieceDate",
    "EcritureLib", "Debit", "Credit", "EcritureLet", "DateLet", "ValidDate",
    "Montantdevise", "Idevise",
]

JOURNAUX = {
    "AC": "Achats",
    "VE": "Ventes",
    "BQ": "Banque",
    "OD": "Opérations diverses",
}

COMPTES = {
    "101000": "Capital social",
    "281830": "Amortissements matériel bureau",
    "401000": "Fournisseurs",
    "411000": "Clients",
    "421000": "Personnel - rémunérations dues",
    "431000": "Sécurité sociale",
    "445660": "TVA déductible sur ABS",
    "445710": "TVA collectée",
    "512000": "Banque",
    "601000": "Achats matières premières",
    "606100": "Fournitures non stockables (eau, énergie)",
    "606300": "Fournitures d'entretien et petit équipement",
    "613200": "Locations immobilières",
    "615000": "Entretien et réparations",
    "616000": "Primes d'assurances",
    "622600": "Honoraires",
    "623000": "Publicité, publications, relations publiques",
    "641000": "Rémunérations du personnel",
    "645000": "Charges de sécurité sociale",
    "681100": "Dotations aux amortissements",
    "701000": "Ventes de produits finis",
    "706000": "Prestations de services",
}

COMPTES_CHARGES_ACHATS = ["601000", "606100", "606300", "615000", "616000", "622600", "623000"]
COMPTES_PRODUITS = ["701000", "706000"]

FOURNISSEURS = [
    "SARL DUPONT FOURNITURES", "SAS MARTIN INDUSTRIE", "EURL BERNARD CONSEIL",
    "SA PETIT ENERGIE", "SARL ROUX MAINTENANCE",
]
CLIENTS = [
    "SAS DURAND & FILS", "SARL LEROY DISTRIBUTION", "SA MOREAU GROUPE",
    "EURL FOURNIER SERVICES", "SAS GIRARD TECHNOLOGIES",
]

CENTIME = Decimal("0.01")


@dataclass
class ParametresFEC:
    siren: str = "123456789"
    date_debut: date = date(2025, 1, 1)
    date_fin: date = date(2025, 12, 31)
    capital: Decimal = Decimal("15000")
    nb_achats_par_mois: int = 4
    nb_ventes_par_mois: int = 4
    montant_min: Decimal = Decimal("200")
    montant_max: Decimal = Decimal("5000")
    taux_tva: Decimal = Decimal("0.20")
    salaire_brut_mensuel: Decimal = Decimal("2500")
    loyer_mensuel: Decimal = Decimal("1200")
    dotation_amortissements: Decimal = Decimal("1500")
    graine: int | None = None


def arrondir(montant):
    return Decimal(montant).quantize(CENTIME, rounding=ROUND_HALF_UP)


def nom_fichier_fec(siren, date_cloture):
    """Nom réglementaire : SIREN + 'FEC' + date de clôture AAAAMMJJ."""
    return f"{siren}FEC{date_cloture:%Y%m%d}.txt"


def _mois_de_l_exercice(debut, fin):
    courant = date(debut.year, debut.month, 1)
    while courant <= fin:
        yield courant
        courant = date(courant.year + courant.month // 12, courant.month % 12 + 1, 1)


def _fin_de_mois(premier_jour):
    suivant = date(premier_jour.year + premier_jour.month // 12, premier_jour.month % 12 + 1, 1)
    return suivant - timedelta(days=1)


def _date_aleatoire(rng, debut, fin):
    return debut + timedelta(days=rng.randint(0, (fin - debut).days))


class _Generateur:
    def __init__(self, params):
        self.p = params
        self.rng = random.Random(params.graine)
        self.operations = []  # (date, journal, piece_ref, libelle, [(compte, aux_num, aux_lib, debit, credit)])

    def ajouter(self, jour, journal, piece_ref, libelle, lignes):
        self.operations.append((jour, journal, piece_ref, libelle, lignes))

    def montant_aleatoire(self):
        cents = self.rng.randint(int(self.p.montant_min * 100), int(self.p.montant_max * 100))
        return arrondir(Decimal(cents) / 100)

    def borner(self, jour):
        return min(max(jour, self.p.date_debut), self.p.date_fin)

    def generer(self):
        p = self.p
        self.ajouter(p.date_debut, "OD", f"OUV{p.date_debut.year}-001", "Apport en capital", [
            ("512000", "", "", arrondir(p.capital), Decimal(0)),
            ("101000", "", "", Decimal(0), arrondir(p.capital)),
        ])

        num_achat = num_vente = 0
        for premier_jour in _mois_de_l_exercice(p.date_debut, p.date_fin):
            debut_mois = max(premier_jour, p.date_debut)
            fin_mois = min(_fin_de_mois(premier_jour), p.date_fin)

            for _ in range(p.nb_achats_par_mois):
                num_achat += 1
                self._achat(f"FA{num_achat:05d}", _date_aleatoire(self.rng, debut_mois, fin_mois))
            for _ in range(p.nb_ventes_par_mois):
                num_vente += 1
                self._vente(f"FV{num_vente:05d}", _date_aleatoire(self.rng, debut_mois, fin_mois))

            if p.loyer_mensuel > 0:
                self._loyer(debut_mois)
            if p.salaire_brut_mensuel > 0:
                self._salaires(fin_mois)

        if p.dotation_amortissements > 0:
            montant = arrondir(p.dotation_amortissements)
            self.ajouter(p.date_fin, "OD", f"AMORT{p.date_fin.year}", "Dotation aux amortissements", [
                ("681100", "", "", montant, Decimal(0)),
                ("281830", "", "", Decimal(0), montant),
            ])

        return self._vers_dataframe()

    def _achat(self, piece, jour):
        fournisseur = self.rng.choice(FOURNISSEURS)
        aux_num = f"F{FOURNISSEURS.index(fournisseur) + 1:04d}"
        ht = self.montant_aleatoire()
        tva = arrondir(ht * self.p.taux_tva)
        ttc = ht + tva
        libelle = f"Facture {fournisseur}"
        self.ajouter(jour, "AC", piece, libelle, [
            (self.rng.choice(COMPTES_CHARGES_ACHATS), "", "", ht, Decimal(0)),
            ("445660", "", "", tva, Decimal(0)),
            ("401000", aux_num, fournisseur, Decimal(0), ttc),
        ])
        reglement = jour + timedelta(days=self.rng.randint(15, 45))
        if reglement <= self.p.date_fin:
            self.ajouter(reglement, "BQ", f"RGT-{piece}", f"Règlement {fournisseur}", [
                ("401000", aux_num, fournisseur, ttc, Decimal(0)),
                ("512000", "", "", Decimal(0), ttc),
            ])

    def _vente(self, piece, jour):
        client = self.rng.choice(CLIENTS)
        aux_num = f"C{CLIENTS.index(client) + 1:04d}"
        ht = self.montant_aleatoire()
        tva = arrondir(ht * self.p.taux_tva)
        ttc = ht + tva
        libelle = f"Facture {client}"
        self.ajouter(jour, "VE", piece, libelle, [
            ("411000", aux_num, client, ttc, Decimal(0)),
            (self.rng.choice(COMPTES_PRODUITS), "", "", Decimal(0), ht),
            ("445710", "", "", Decimal(0), tva),
        ])
        encaissement = jour + timedelta(days=self.rng.randint(15, 60))
        if encaissement <= self.p.date_fin:
            self.ajouter(encaissement, "BQ", f"ENC-{piece}", f"Encaissement {client}", [
                ("512000", "", "", ttc, Decimal(0)),
                ("411000", aux_num, client, Decimal(0), ttc),
            ])

    def _loyer(self, jour):
        montant = arrondir(self.p.loyer_mensuel)
        self.ajouter(jour, "BQ", f"LOY{jour:%Y%m}", f"Loyer {jour:%m/%Y}", [
            ("613200", "", "", montant, Decimal(0)),
            ("512000", "", "", Decimal(0), montant),
        ])

    def _salaires(self, fin_mois):
        brut = arrondir(self.p.salaire_brut_mensuel)
        cotis_salariales = arrondir(brut * Decimal("0.22"))
        cotis_patronales = arrondir(brut * Decimal("0.42"))
        net = brut - cotis_salariales
        self.ajouter(fin_mois, "OD", f"PAIE{fin_mois:%Y%m}", f"Salaires {fin_mois:%m/%Y}", [
            ("641000", "", "", brut, Decimal(0)),
            ("645000", "", "", cotis_patronales, Decimal(0)),
            ("421000", "", "", Decimal(0), net),
            ("431000", "", "", Decimal(0), cotis_salariales + cotis_patronales),
        ])
        paiement = self.borner(fin_mois + timedelta(days=1))
        self.ajouter(paiement, "BQ", f"VIR-PAIE{fin_mois:%Y%m}", f"Virement salaires {fin_mois:%m/%Y}", [
            ("421000", "", "", net, Decimal(0)),
            ("512000", "", "", Decimal(0), net),
        ])

    def _vers_dataframe(self):
        # Numérotation chronologique et continue des écritures
        self.operations.sort(key=lambda op: (op[0], op[2]))
        lignes = []
        for numero, (jour, journal, piece, libelle, ecritures) in enumerate(self.operations, start=1):
            for compte, aux_num, aux_lib, debit, credit in ecritures:
                lignes.append({
                    "JournalCode": journal,
                    "JournalLib": JOURNAUX[journal],
                    "EcritureNum": f"{numero:06d}",
                    "EcritureDate": f"{jour:%Y%m%d}",
                    "CompteNum": compte,
                    "CompteLib": COMPTES[compte],
                    "CompAuxNum": aux_num,
                    "CompAuxLib": aux_lib,
                    "PieceRef": piece,
                    "PieceDate": f"{jour:%Y%m%d}",
                    "EcritureLib": libelle,
                    "Debit": f"{debit:.2f}".replace(".", ","),
                    "Credit": f"{credit:.2f}".replace(".", ","),
                    "EcritureLet": "",
                    "DateLet": "",
                    "ValidDate": f"{jour:%Y%m%d}",
                    "Montantdevise": "",
                    "Idevise": "",
                })
        return pd.DataFrame(lignes, columns=COLONNES_FEC)


def generer_fec(params=None):
    """Retourne un DataFrame FEC (toutes colonnes en texte, format réglementaire)."""
    params = params or ParametresFEC()
    if params.date_fin < params.date_debut:
        raise ValueError("La date de fin d'exercice doit être postérieure à la date de début")
    if not (len(params.siren) == 9 and params.siren.isdigit()):
        raise ValueError("Le SIREN doit comporter exactement 9 chiffres")
    if params.montant_max < params.montant_min:
        raise ValueError("Le montant maximum doit être supérieur au montant minimum")
    return _Generateur(params).generer()


def fec_vers_texte(df, separateur="\t"):
    """Sérialise le FEC au format texte (une ligne d'en-tête, lignes séparées par CRLF)."""
    return df.to_csv(sep=separateur, index=False, lineterminator="\r\n")


def controler_equilibre(df):
    """Retourne les écritures déséquilibrées (DataFrame vide si le FEC est équilibré)."""
    montants = df[["EcritureNum"]].copy()
    montants["Debit"] = df["Debit"].str.replace(",", ".").map(Decimal)
    montants["Credit"] = df["Credit"].str.replace(",", ".").map(Decimal)
    sommes = montants.groupby("EcritureNum")[["Debit", "Credit"]].sum()
    return sommes[sommes["Debit"] != sommes["Credit"]]
