import streamlit as st

st.set_page_config(page_title="Projet FEC Data", page_icon="📊", layout="wide")

st.title("Projet FEC Data")
st.markdown(
    """
    Outils d'analyse de Fichiers des Écritures Comptables (FEC).

    - **Génération FEC** : crée un FEC fictif et équilibré, téléchargeable et
      réutilisable par le pipeline d'import (`main.py`).
    """
)
st.page_link("pages/1_Generation_FEC.py", label="Générer un FEC", icon="🧾")
