import streamlit as st

generation = st.Page(
    "pages/generation_fec.py", title="Génération FEC", icon=":material/receipt_long:", default=True
)

dashboard = st.Page(
    "pages/dashboard.py", title="dashboard", icon=":material/dashboard:"
)

etat = st.Page(
    "pages/etat.py", title="Etat", icon=":material/table_eye:"
)

pg = st.navigation(
    {
        "Chargement des données" : [generation],
        "Analyse" : [dashboard, etat],
    },
    position="sidebar", expanded=True)

pg.run()