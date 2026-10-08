import streamlit as st

st.set_page_config(page_title="FEC Data", layout="wide")

generation = st.Page(
    "pages/generation_fec.py", title="Génération FEC", icon=":material/receipt_long:", default=True
)

fichiers = st.Page(
    "pages/fichiers_generes.py", title="Fichiers générés", icon=":material/folder_delete:"
)

dashboard = st.Page(
    "pages/dashboard.py", title="dashboard", icon=":material/dashboard:"
)

etat = st.Page(
    "pages/etat.py", title="Etat", icon=":material/table_eye:"
)

pg = st.navigation(
    {
        "Chargement des données" : [generation, fichiers],
        "Analyse" : [dashboard, etat],
    },
    position="sidebar", expanded=True)

pg.run()