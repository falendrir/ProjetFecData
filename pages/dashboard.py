from html import escape

import duckdb
import plotly.graph_objects as go
import streamlit as st

from data import indicateurs as ind
from data.transform_data import DB_PATH

BLEU = "#1F4E8C"
OCRE = "#E0A25F"
NEGATIF = "#B23B12"
ENCRE = "#0F1B2D"
GRIS = "#4A5568"
MOIS = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."]

STYLE = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');
.stApp {{ background: #F4F6F9; }}
.st-key-carte_graphique, .st-key-carte_charges {{ background: #FFFFFF; border-color: #DDE2EA !important; border-radius: 10px; }}
.db {{ font-family: 'IBM Plex Sans', system-ui, sans-serif; color: {ENCRE}; font-variant-numeric: tabular-nums; }}
.db .mono {{ font-family: 'IBM Plex Mono', monospace; font-size: 0.92em; color: {GRIS}; }}
.db .neg {{ color: {NEGATIF}; }}
.db-surtitre {{ font-size: 12px; font-weight: 600; letter-spacing: .12em; text-transform: uppercase; color: {GRIS}; }}
.db-titre {{ margin: 6px 0 8px; font-size: 34px; line-height: 1.15; font-weight: 600; letter-spacing: -.01em; }}
.db-meta {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; font-size: 14px; color: {GRIS}; }}
.db-badge {{ display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; background: #E6EEF8; color: #1A3F70; }}
.db-badge.alerte {{ background: #FBEAE4; color: {NEGATIF}; }}
.db-carte {{ background: #FFFFFF; border: 1px solid #DDE2EA; border-radius: 10px; padding: 22px 24px; }}
.db-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; }}
.db-kpis .db-carte {{ display: flex; flex-direction: column; gap: 10px; }}
.db-libelle {{ font-size: 13px; font-weight: 500; color: {GRIS}; }}
.db-valeur {{ font-size: 30px; font-weight: 600; letter-spacing: -.01em; }}
.db-note {{ font-size: 13px; color: {GRIS}; }}
.db-h2 {{ margin: 0 0 4px; font-size: 17px; font-weight: 600; }}
.db-position {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 16px 24px; margin-top: 14px; }}
.db-position > div {{ display: flex; flex-direction: column; gap: 4px; padding-left: 14px; border-left: 1px solid #DDE2EA; }}
.db-position .db-valeur {{ font-size: 20px; }}
.db-poste {{ display: flex; flex-direction: column; gap: 6px; margin-top: 14px; }}
.db-poste-ligne {{ display: flex; justify-content: space-between; gap: 12px; font-size: 13px; }}
.db-poste-ligne span:first-child {{ min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.db-jauge {{ height: 8px; border-radius: 4px; background: #EEF1F5; overflow: hidden; }}
.db-jauge div {{ height: 100%; border-radius: 4px; background: {OCRE}; }}
.db-defile {{ overflow-x: auto; }}
.db-table {{ width: 100%; min-width: 560px; border-collapse: collapse; font-size: 14px; }}
.db-table th {{ padding: 10px 12px; text-align: left; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; color: {GRIS}; border-bottom: 1px solid #DDE2EA; }}
.db-table td {{ padding: 11px 12px; border-bottom: 1px solid #EEF1F5; }}
.db-table .num {{ text-align: right; }}
.db-table tr.sous-total td {{ background: #F7F9FB; font-weight: 600; border-bottom-color: #DDE2EA; }}
.db-table tr.final td {{ background: {ENCRE}; color: #FFFFFF; font-weight: 600; border: 0; }}
.db-mensuel {{ width: 100%; min-width: 560px; border-collapse: collapse; font-size: 12px; text-align: center; }}
.db-mensuel th {{ font-weight: 500; color: {GRIS}; padding: 4px 2px; }}
.db-mensuel td {{ font-weight: 500; padding: 4px 2px; }}
.db-pied {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; font-size: 12px; color: {GRIS}; }}
</style>
"""


def nombre(v, decimales=2):
    texte = f"{abs(v):,.{decimales}f}".replace(",", " ").replace(".", ",")
    return ("−" if round(v, decimales) < 0 else "") + texte


def euros(v):
    return f"{nombre(v)} €"


def classe(v):
    return "neg" if round(v, 2) < 0 else ""


def pourcentage(v):
    return f"{nombre(v * 100, 1)} %"


def date_fr(d):
    return d.strftime("%d/%m/%Y")


# Aussi déclaré ici : une URL ouverte directement avant la page d'accueil ne passe pas par main.py
st.set_page_config(page_title="Tableau de bord financier", layout="wide")
st.html(STYLE)

if not DB_PATH.exists():
    st.info("Aucune donnée : générez un FEC puis cliquez sur « Enregistrer et transformer ».")
    st.page_link("pages/generation_fec.py", label="Générer un FEC", icon=":material/receipt_long:")
    st.stop()

with duckdb.connect(str(DB_PATH), read_only=True) as con:
    if not ind.table_existe(con, "raw_fec"):
        st.info("Aucune donnée : générez un FEC puis cliquez sur « Enregistrer et transformer ».")
        st.page_link("pages/generation_fec.py", label="Générer un FEC", icon=":material/receipt_long:")
        st.stop()

    debut_exercice, fin_exercice = ind.exercice(con)
    choix_periodes = ind.periodes(debut_exercice, fin_exercice)
    infos = ind.informations_fichier(con)

    col_titre, col_periode = st.columns([3, 2], vertical_alignment="bottom")
    with col_periode:
        periode = st.segmented_control(
            "Période", list(choix_periodes), default="Exercice", label_visibility="collapsed", key="periode"
        ) or "Exercice"
    debut, fin = choix_periodes[periode]

    soldes = ind.soldes_par_compte(con, debut, fin)
    soldes_cumules = ind.soldes_par_compte(con, debut_exercice, fin)
    evolution = ind.evolution_mensuelle(con, debut, fin)

cles = ind.indicateurs_cles(soldes)
sig = ind.soldes_intermediaires(soldes)
postes = ind.structure_charges(soldes)
bilan = ind.position(soldes_cumules)

# En-tête
meta = []
if infos["siren"]:
    meta.append(f"<span>SIREN {infos['siren'][:3]} {infos['siren'][3:6]} {infos['siren'][6:]}</span>")
if infos["fichier"]:
    meta.append(f"<span class='mono'>{escape(infos['fichier'])}</span>")
meta.append(f"<span>{infos['lignes']} lignes · {infos['ecritures']} écritures</span>")
if infos["desequilibrees"]:
    meta.append(f"<span class='db-badge alerte'>{infos['desequilibrees']} écritures déséquilibrées</span>")
else:
    meta.append("<span class='db-badge'>✓ Écritures équilibrées</span>")
libelle_periode = "Exercice" if periode == "Exercice" else f"Trimestre {periode[1:]}"
with col_titre:
    st.html(f"""
    <div class="db">
      <div class="db-surtitre">{libelle_periode} du {date_fr(debut)} au {date_fr(fin)}</div>
      <h1 class="db-titre">Tableau de bord financier</h1>
      <div class="db-meta">{''.join(meta)}</div>
    </div>""")

# Indicateurs clés
part_charges = cles["charges"] / cles["ca"] if cles["ca"] else None
kpis = [
    ("Chiffre d'affaires", euros(cles["ca"]), "", "Comptes 70"),
    ("Charges", euros(cles["charges"]), "",
     f"{pourcentage(part_charges)} du chiffre d'affaires" if part_charges is not None else "Comptes 6"),
    ("Résultat net", euros(cles["resultat"]), classe(cles["resultat"]),
     "Perte de la période" if cles["resultat"] < 0 else "Bénéfice de la période"),
    ("Marge nette", pourcentage(cles["marge"]) if cles["marge"] is not None else "—",
     classe(cles["marge"] or 0), "Résultat net / chiffre d'affaires"),
]
st.html('<div class="db db-kpis">' + "".join(
    f'<div class="db-carte"><div class="db-libelle">{libelle}</div>'
    f'<div class="db-valeur {cls}">{valeur}</div><div class="db-note">{note}</div></div>'
    for libelle, valeur, cls, note in kpis
) + "</div>")

# Position de bilan
st.html(f"""
<div class="db db-carte">
  <h2 class="db-h2" style="font-size:15px">Position au {date_fr(fin)}</h2>
  <div class="db-position">{''.join(
    f'<div><div class="db-note">{libelle} · {comptes}</div>'
    f'<div class="db-valeur {classe(valeur)}">{euros(valeur)}</div>'
    f'<div class="db-note" style="font-size:12px">{note}</div></div>'
    for libelle, comptes, valeur, note in bilan
  )}</div>
</div>""")

# Évolution mensuelle et structure des charges
col_graphique, col_charges = st.columns([2, 1], gap="medium")

with col_graphique, st.container(border=True, key="carte_graphique"):
    st.html('<div class="db"><h2 class="db-h2">Produits et charges par mois</h2></div>')
    une_annee = evolution["Mois"].dt.year.nunique() <= 1
    mois = [MOIS[m.month - 1] if une_annee else f"{MOIS[m.month - 1]} {m:%y}" for m in evolution["Mois"]]
    fig = go.Figure()
    fig.add_bar(x=mois, y=evolution["Produits"], name="Produits", marker_color=BLEU,
                hovertemplate="%{x}<br>Produits : %{y:,.2f} €<extra></extra>")
    fig.add_bar(x=mois, y=evolution["Charges"], name="Charges", marker_color=OCRE,
                hovertemplate="%{x}<br>Charges : %{y:,.2f} €<extra></extra>")
    fig.update_layout(
        barmode="group", bargap=0.35, bargroupgap=0.08, height=320,
        separators=", ", font=dict(family="IBM Plex Sans, sans-serif", color=GRIS, size=12),
        margin=dict(l=0, r=0, t=8, b=0), plot_bgcolor="#FFFFFF", paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", x=1, xanchor="right", y=1.12),
        yaxis=dict(tickformat=",.0f", ticksuffix=" €", gridcolor="#E8ECF1", zeroline=False),
        xaxis=dict(showgrid=False, tickangle=0),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.html(f"""
    <div class="db db-defile" style="border-top:1px solid #E8ECF1;padding-top:12px">
      <table class="db-mensuel">
        <tr><th style="text-align:left">Résultat (k€)</th>{''.join(f'<th>{m}</th>' for m in mois)}</tr>
        <tr><td></td>{''.join(f'<td class="{classe(r)}">{"+" if r >= 0 else ""}{nombre(r / 1000, 1)}</td>' for r in evolution["Resultat"])}</tr>
      </table>
    </div>""")

with col_charges, st.container(border=True, key="carte_charges"):
    plus_gros = max((montant for _, _, montant in postes), default=0)
    lignes_postes = "".join(
        f"""<div class="db-poste">
          <div class="db-poste-ligne"><span><span class="mono">{escape(compte)}</span> {escape(libelle)}</span>
          <span style="font-weight:600">{pourcentage(montant / cles['charges']) if cles['charges'] else '—'}</span></div>
          <div class="db-jauge"><div style="width:{(montant / plus_gros * 100) if plus_gros else 0:.1f}%"></div></div>
          <div class="db-note" style="font-size:12px">{euros(montant)}</div>
        </div>"""
        for compte, libelle, montant in postes
    ) or '<div class="db-note" style="margin-top:14px">Aucune charge sur la période.</div>'
    st.html(f"""
    <div class="db">
      <h2 class="db-h2">Structure des charges</h2>
      <div class="db-note">Part de chaque poste dans {euros(cles['charges'])}</div>
      {lignes_postes}
    </div>""")

# Soldes intermédiaires de gestion
def part_ca(ligne):
    """% du CA : signé pour les soldes, en valeur absolue pour les postes de détail."""
    if not cles["ca"]:
        return "—"
    part = ligne.montant / cles["ca"]
    return pourcentage(part if (ligne.sous_total or ligne.final) else abs(part))


lignes_sig = "".join(
    f"""<tr class="{'final' if l.final else 'sous-total' if l.sous_total else ''}">
      <td>{escape(l.libelle)}</td><td class="mono">{escape(l.comptes)}</td>
      <td class="num {classe(l.montant) if l.sous_total else ''}">{nombre(l.montant)}</td>
      <td class="num {classe(l.montant) if l.sous_total else ''}">{part_ca(l)}</td>
    </tr>"""
    for l in sig
)
st.html(f"""
<div class="db db-carte">
  <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:8px;margin-bottom:12px">
    <h2 class="db-h2">Soldes intermédiaires de gestion</h2>
    <div class="db-note">{libelle_periode} · en euros</div>
  </div>
  <div class="db-defile">
    <table class="db-table">
      <thead><tr><th>Poste</th><th>Comptes</th><th class="num">Montant</th><th class="num">% du CA</th></tr></thead>
      <tbody>{lignes_sig}</tbody>
    </table>
  </div>
</div>""")

maj = infos["date_transformation"]
st.html(f"""
<div class="db db-pied">
  <span>Données issues du FEC généré · format article A47 A-1 du LPF</span>
  <span>{f"Mis à jour le {maj:%d/%m/%Y à %H:%M}" if maj else ""}</span>
</div>""")
