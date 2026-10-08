from datetime import datetime

import pandas as pd
import streamlit as st

from data.fec_generator import DOSSIER_UPLOADS

st.title("Fichiers générés")
st.caption(f"FEC enregistrés dans {DOSSIER_UPLOADS}")

fichiers = sorted(DOSSIER_UPLOADS.glob("*.txt")) if DOSSIER_UPLOADS.exists() else []

if "message_suppression" in st.session_state:
    st.success(st.session_state.pop("message_suppression"))

if not fichiers:
    st.info("Aucun fichier généré pour le moment.")
    st.stop()

tableau = pd.DataFrame({
    "Supprimer": False,
    "Fichier": [f.name for f in fichiers],
    "Taille (Ko)": [round(f.stat().st_size / 1024, 1) for f in fichiers],
    "Modifié le": [datetime.fromtimestamp(f.stat().st_mtime) for f in fichiers],
})

selection = st.data_editor(
    tableau,
    hide_index=True,
    width="stretch",
    disabled=["Fichier", "Taille (Ko)", "Modifié le"],
    column_config={
        "Supprimer": st.column_config.CheckboxColumn("Supprimer"),
        "Modifié le": st.column_config.DatetimeColumn("Modifié le", format="DD/MM/YYYY HH:mm"),
    },
    key="fichiers_generes",
)

a_supprimer = selection.loc[selection["Supprimer"], "Fichier"].tolist()


def supprimer(noms):
    for nom in noms:
        (DOSSIER_UPLOADS / nom).unlink(missing_ok=True)
    st.session_state["message_suppression"] = f"{len(noms)} fichier(s) supprimé(s)."
    st.session_state.pop("fichiers_generes", None)
    st.rerun()


@st.dialog("Confirmer la suppression")
def confirmer(noms):
    st.write(f"Supprimer définitivement {len(noms)} fichier(s) ?")
    st.markdown("\n".join(f"- `{nom}`" for nom in noms))
    if st.button("Supprimer", type="primary"):
        supprimer(noms)


col_sel, col_tout = st.columns(2)
with col_sel:
    if st.button(f"Supprimer la sélection ({len(a_supprimer)})", type="primary", disabled=not a_supprimer):
        confirmer(a_supprimer)
with col_tout:
    if st.button("Tout supprimer"):
        confirmer([f.name for f in fichiers])
