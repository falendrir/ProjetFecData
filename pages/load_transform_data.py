import time
import streamlit as st
from pathlib import Path
from data.transform_data import all_transform

DOSSIER_UPLOADS = Path(__file__).parent / "uploads"
DOSSIER_UPLOADS.mkdir(exist_ok=True)

fichier = st.file_uploader("Choisis un fichier", type=["csv", "txt"])

if fichier is not None:
    chemin = DOSSIER_UPLOADS / Path(fichier.name).name
    chemin.write_bytes(fichier.getvalue())
    st.success(f"Fichier enregistré : {chemin}")

    if st.button("Transforme ton fichier"):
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

if "resultat" in st.session_state:
    st.dataframe(st.session_state["resultat"])