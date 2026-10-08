import streamlit as st

load = st.Page(
    "pages/load_transform_data.py", title="Load and Transform", icon=":material/dashboard:", default=True
)

dashboard = st.Page(
    "pages/dashboard.py", title="dashboard", icon=":material/dashboard:"
)

etat = st.Page(
    "pages/etat.py", title="Etat", icon=":material/table_eye:"
)

pg = st.navigation(
    {
        "Chargement des données" : [load],
        "Analyse" : [dashboard, etat],
    },
    position="sidebar", expanded=True)

pg.run()