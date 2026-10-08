import duckdb
import streamlit as st
from pathlib import Path
import plotly.graph_objects as go

st.title("Dashboard")

DB_PATH = Path(__file__).parent.parent / "data/fec.duckdb"  # à adapter à ton projet

with st.container():
    a, b = st.columns(2)

    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        total_produits = con.execute("SELECT COALESCE(SUM(Produits), 0) FROM Produits").fetchone()[0]
        total_charges = con.execute("SELECT COALESCE(SUM(Charges), 0) FROM Charges").fetchone()[0]

    a.metric("**Produits** :material/trending_up:", f"{total_produits:,.2f} €".replace(",", " ").replace(".", ","),help="Somme des comptes 7", border=True)
    b.metric("**Charges** :material/trending_down:", f"{total_charges:,.2f} €".replace(",", " ").replace(".", ","), help="Somme des comptes 6", border=True)

    st.metric("**Résultat** :material/Earthquake:", f"{total_produits - total_charges:,.2f} €".replace(",", " ").replace(".", ","), border=True)


with st.container():
    st.subheader("Variation mensuel produits et charges")

    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        df = con.execute("SELECT * FROM ResultatMensuel ORDER BY Mois").df()

    fig = go.Figure()

    fig.add_bar(x=df["Mois"], y=df["Produits"], name="Produits")
    fig.add_bar(x=df["Mois"], y=df["Charges"], name="Charges")
    fig.add_scatter(x=df["Mois"], y=df["Resultat"], name="Résultat", mode="lines+markers")

    fig.update_layout(
        barmode="group",
        separators=", ",  # virgule décimale, espace pour les milliers
        yaxis_tickformat=",.0f",
        legend=dict(orientation="h", y=-0.2),
    )
    fig.update_xaxes(tickformat="%b %Y")

    st.plotly_chart(fig, use_container_width=True)