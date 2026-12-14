"""Interactive partner portfolio dashboard.

    streamlit run dashboard.py
"""
from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from partnerkit import metrics, plays

ROOT = Path(__file__).resolve().parent
ICON = {"GREEN": "🟢", "AMBER": "🟠", "RED": "🔴"}

st.set_page_config(page_title="Azure Partner Success", page_icon="☁️", layout="wide")
st.title("Azure Partner Success Dashboard")
st.caption("Fictional demo data: 30 Azure partners, Nov 2025 to Nov 2026.")


@st.cache_data
def load_all(data_dir: str):
    p, c, o = metrics.load(data_dir)
    return p, c, o


partners, consumption, opps = load_all(str(ROOT / "data"))
as_of = pd.Timestamp(st.sidebar.date_input("As of", value=pd.Timestamp("2026-11-30")))
segments = st.sidebar.multiselect("Segment", sorted(partners["segment"].unique()))
if segments:
    partners = partners[partners["segment"].isin(segments)]
    consumption = consumption[consumption["partner_id"].isin(partners["partner_id"])]
    opps = opps[opps["partner_id"].isin(partners["partner_id"])]

mrr = metrics.monthly_revenue(consumption)
months = list(mrr.columns)
r = metrics.net_revenue_retention(mrr, months[0], months[-1])
health = metrics.health_scores(partners, mrr, as_of)
renewals = metrics.renewals_due(health)
found = plays.find_plays(consumption, partners)
pipeline = metrics.weighted_pipeline(opps, as_of)

k = st.columns(5)
k[0].metric("Net Revenue Retention", f"{r.nrr_pct}%", help="Target 100%+; Nov 2025 vs Nov 2026", border=True)
k[1].metric("Gross Revenue Retention", f"{r.grr_pct}%", border=True)
k[2].metric("Partners at risk", int((health["status"] == "RED").sum()), border=True)
k[3].metric("Renewals next 90 days", len(renewals), border=True)
k[4].metric("Weighted pipeline", f"${pipeline['weighted_value'].sum():,.0f}", border=True)

left, right = st.columns(2)
with left:
    st.markdown("#### Partner health")
    st.altair_chart(alt.Chart(health).mark_bar().encode(
        y=alt.Y("partner_name:N", sort="x", title=None),
        x=alt.X("health_score:Q", scale=alt.Scale(domain=[0, 100]), title="Health score"),
        color=alt.Color("status:N", scale=alt.Scale(domain=["GREEN", "AMBER", "RED"],
                                                    range=["#2e7d32", "#e07a2e", "#b42318"]), legend=None),
        tooltip=["partner_name", "health_score", "status", "reasons"]).properties(height=520),
        use_container_width=True)
with right:
    st.markdown("#### Renewals due in 90 days")
    st.dataframe(renewals, hide_index=True, use_container_width=True)
    st.markdown("#### Top upsell and cross-sell plays")
    st.dataframe(found.head(15), hide_index=True, use_container_width=True)

st.markdown("#### Partner drill-down")
choice = st.selectbox("Partner", health["partner_name"])
pid = health.loc[health["partner_name"] == choice, "partner_id"].iloc[0]
row = health.set_index("partner_id").loc[pid]
st.write(f"{ICON[row.status]} **{row.health_score}/100** · MRR ${row.current_mrr:,.0f} · "
         f"renewal in {row.days_to_renewal} days · {row.reasons or 'no watch points'}")
mix = consumption[consumption["partner_id"] == pid]
if not mix.empty:
    st.altair_chart(alt.Chart(mix).mark_area().encode(
        x=alt.X("month:O", title="Month"), y=alt.Y("sum(revenue_cad):Q", title="Azure consumption ($/month)"),
        color=alt.Color("service:N")), use_container_width=True)
st.dataframe(found[found["partner_id"] == pid], hide_index=True, use_container_width=True)
st.dataframe(opps[opps["partner_id"] == pid], hide_index=True, use_container_width=True)
