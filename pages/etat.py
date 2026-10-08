import duckdb
import streamlit as st
from pathlib import Path

st.title("Etat")

DB_PATH = Path(__file__).parent.parent / "data/fec.duckdb"  # à adapter à ton projet


with st.container():
    st.subheader("Balance")
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        df = con.execute("SELECT * FROM balance").df()

    styler = df.style.format(
        {"Debit": "{:,.2f}", "Credit": "{:,.2f}", "Solde": "{:,.2f}"},
        thousands=" ",
        decimal=",",
    )

    st.dataframe(
        styler,
        use_container_width=True,
        hide_index=True,
    )


with st.container():
    st.subheader("Grand Livre")
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        df = con.execute("SELECT * FROM GrandLivreCdr").df()

    styler = df.style.format(
        {"Debit": "{:,.2f}", "Credit": "{:,.2f}", "Solde": "{:,.2f}"},
        thousands=" ",
        decimal=",",
    )

    st.dataframe(
        styler,
        use_container_width=True,
        hide_index=True,
    )


with st.container():
    st.subheader("Plan comptable")
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        df = con.execute("SELECT * FROM pcg").df()

    styler = df.style.format(
        {"Debit": "{:,.2f}", "Credit": "{:,.2f}", "Solde": "{:,.2f}"},
        thousands=" ",
        decimal=",",
    )

    st.dataframe(
        styler,
        use_container_width=True,
        hide_index=True,
    )