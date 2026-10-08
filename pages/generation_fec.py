import time
from datetime import date
from decimal import Decimal
from pathlib import Path

import streamlit as st

from data.fec_generator import (
    ParametresFEC,
    controler_equilibre,
    fec_vers_texte,
    generer_fec,
    nom_fichier_fec,
)
from data.transform_data import all_transform

DOSSIER_UPLOADS = Path(__file__).parent / "uploads"
SEPARATEURS = {"Tabulation": "\t", "Barre verticale (|)": "|", "Point-virgule (;)": ";"}

st.title("Génération d'un FEC")
st.caption("Crée un fichier des écritures comptables fictif, conforme à l'article A47 A-1 du LPF.")

with st.form("parametres_fec"):
    col1, col2, col3 = st.columns(3)
    with col1:
        st.subheader("Société")
        siren = st.text_input("SIREN", value="123456789", max_chars=9)
        date_debut = st.date_input("Début d'exercice", value=date(2025, 1, 1), format="DD/MM/YYYY")
        date_fin = st.date_input("Clôture d'exercice", value=date(2025, 12, 31), format="DD/MM/YYYY")
        capital = st.number_input("Capital social (€)", min_value=0.0, value=15000.0, step=1000.0)
    with col2:
        st.subheader("Activité")
        nb_achats = st.number_input("Factures d'achat par mois", min_value=0, max_value=200, value=4)
        nb_ventes = st.number_input("Factures de vente par mois", min_value=0, max_value=200, value=4)
        montant_min, montant_max = st.slider(
            "Montant HT des factures (€)", min_value=0, max_value=50000, value=(200, 5000), step=100
        )
        taux_tva = st.selectbox("Taux de TVA", options=[20.0, 10.0, 5.5, 2.1], format_func=lambda t: f"{t:g} %")
    with col3:
        st.subheader("Charges récurrentes")
        salaire = st.number_input("Salaire brut mensuel (€)", min_value=0.0, value=2500.0, step=100.0)
        loyer = st.number_input("Loyer mensuel (€)", min_value=0.0, value=1200.0, step=100.0)
        dotation = st.number_input("Dotation aux amortissements (€)", min_value=0.0, value=1500.0, step=100.0)
        graine = st.number_input(
            "Graine aléatoire (0 = aléatoire)", min_value=0, value=0,
            help="Une même graine produit toujours le même fichier.",
        )

    separateur = st.radio("Séparateur", options=list(SEPARATEURS), horizontal=True)
    genere = st.form_submit_button("Générer le FEC", type="primary")

if genere:
    params = ParametresFEC(
        siren=siren.strip(),
        date_debut=date_debut,
        date_fin=date_fin,
        capital=Decimal(str(capital)),
        nb_achats_par_mois=int(nb_achats),
        nb_ventes_par_mois=int(nb_ventes),
        montant_min=Decimal(montant_min),
        montant_max=Decimal(montant_max),
        taux_tva=Decimal(str(taux_tva)) / 100,
        salaire_brut_mensuel=Decimal(str(salaire)),
        loyer_mensuel=Decimal(str(loyer)),
        dotation_amortissements=Decimal(str(dotation)),
        graine=int(graine) or None,
    )
    try:
        st.session_state["fec"] = generer_fec(params)
        st.session_state["fec_nom"] = nom_fichier_fec(params.siren, params.date_fin)
        st.session_state["fec_sep"] = SEPARATEURS[separateur]
    except ValueError as e:
        st.error(str(e))
        st.session_state.pop("fec", None)

if "fec" in st.session_state:
    fec = st.session_state["fec"]
    nom = st.session_state["fec_nom"]

    debit = fec["Debit"].str.replace(",", ".").map(Decimal).sum()
    credit = fec["Credit"].str.replace(",", ".").map(Decimal).sum()
    desequilibrees = controler_equilibre(fec)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Lignes", len(fec))
    m2.metric("Écritures", fec["EcritureNum"].nunique())
    m3.metric("Total débit (€)", f"{debit:,.2f}".replace(",", " "))
    m4.metric("Total crédit (€)", f"{credit:,.2f}".replace(",", " "))

    if desequilibrees.empty:
        st.success("Toutes les écritures sont équilibrées.")
    else:
        st.error(f"{len(desequilibrees)} écritures déséquilibrées.")
        st.dataframe(desequilibrees)

    st.dataframe(fec, width="stretch", hide_index=True, height=400)

    contenu = fec_vers_texte(fec, st.session_state["fec_sep"])
    col_dl, col_save, col_load = st.columns(3)
    with col_dl:
        st.download_button(
            f"Télécharger {nom}",
            data=contenu.encode("utf-8"),
            file_name=nom,
            mime="text/plain",
            type="primary",
        )
    chemin = DOSSIER_UPLOADS / nom
    with col_save:
        enregistrer = st.button("Enregistrer dans uploads")
    with col_load:
        charger = st.button("Enregistrer et transformer", help="Charge le FEC dans DuckDB pour le dashboard et les états.")

    if enregistrer or charger:
        DOSSIER_UPLOADS.mkdir(exist_ok=True)
        chemin.write_bytes(contenu.encode("utf-8"))
        st.success(f"Fichier enregistré : {chemin}")

    if charger:
        debut = time.perf_counter()
        with st.status("Transformation en cours...", expanded=True) as status:
            barre = st.progress(0)

            def maj(frac, msg=""):
                barre.progress(frac, text=msg)

            try:
                st.session_state["resultat"] = all_transform(chemin, progress=maj)
            except Exception as e:
                status.update(label="Erreur pendant la transformation", state="error")
                st.exception(e)
            else:
                duree = time.perf_counter() - debut
                status.update(
                    label=f"Transformation terminée en {duree:.1f} s",
                    state="complete",
                    expanded=False,
                )
