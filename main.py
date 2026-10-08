import streamlit as st

load = st.Page(
    "pages/load_transform_data.py", title="Load and Transform", icon=":material/dashboard:", default=True
)

generation = st.Page(
    "pages/generation_fec.py", title="Génération FEC", icon=":material/receipt_long:"
)

dashboard = st.Page(
    "pages/dashboard.py", title="dashboard", icon=":material/dashboard:"
)

etat = st.Page(
    "pages/etat.py", title="Etat", icon=":material/table_eye:"
)

pg = st.navigation(
    {
        "Chargement des données" : [load, generation],
        "Analyse" : [dashboard, etat],
    },
    position="sidebar", expanded=True)

pg.run()