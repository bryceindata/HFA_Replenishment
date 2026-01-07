import sys
from pathlib import Path
from datetime import datetime

import pandas as pd
import streamlit as st
import plotly.express as px

# ensure repo root on path so `import src...` works
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

from src.simulate import SCENARIOS, run_batch  # noqa: E402

DATA = BASE / "data" / "processed"
REPORTS = BASE / "reports"
REPORTS.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="Replenishment Decision Simulator", layout="wide")

@st.cache_data
def load_csv(name: str) -> pd.DataFrame:
    p = DATA / name
    return pd.read_csv(p) if p.exists() else pd.DataFrame()

st.title("Buyer Replenishment Decision Simulator")
st.caption("Executive-grade: recommendation + why + trade-offs (Service vs Spoilage vs Cash)")

if not (DATA / "inventory_today.csv").exists():
    st.warning("No data found. Run `python src/generate_dummy_data.py` from the repo root.")
    st.stop()

vendors = load_csv("vendors.csv")
skus = load_csv("skus.csv")
inv = load_csv("inventory_today.csv")
promos = load_csv("promotions_upcoming.csv")
hist = load_csv("demand_history.csv")

c1, c2, c3, c4, c5 = st.columns([1.2, 1, 1, 1, 1])
with c1:
    scenario_name = st.selectbox("Scenario", list(SCENARIOS.keys()), index=0)
with c2:
    island = st.selectbox("Island", sorted(inv["island"].unique().tolist()))
with c3:
    target_dos = st.slider("Target Days of Supply", min_value=3.0, max_value=10.0, value=5.0, step=0.5)
with c4:
    cash_budget = st.number_input("Cash Budget ($)", min_value=5000, max_value=150000, value=25000, step=1000)
with c5:
    min_conf = st.selectbox("Min Confidence", ["All", "High", "Medium", "Low"], index=0)

st.divider()

df = run_batch(inv, skus, vendors, hist, promos, scenario_name=scenario_name, island=island,
               target_dos=float(target_dos), cash_budget=float(cash_budget))

if min_conf != "All":
    keep = {"High": ["High"], "Medium": ["High","Medium"], "Low": ["High","Medium","Low"]}[min_conf]
    df = df[df["confidence"].isin(keep)]

m1, m2, m3, m4, m5 = st.columns(5)
with m1:
    st.metric("Total Recommended Spend", f"${df['estimated_spend'].sum():,.0f}")
with m2:
    st.metric("SKUs Recommended (order > 0)", f"{(df['recommended_order_units']>0).sum():,}")
with m3:
    st.metric("Avg Expected DOS Post", f"{df['expected_dos_post'].mean():.1f}")
with m4:
    st.metric("Near-Expiry $ (today)", f"${inv[inv['island']==island]['near_expiry_value'].sum():,.0f}")
with m5:
    st.metric("Promo Uplift (avg)", f"{promos['forecast_uplift_pct'].mean():.1f}%")

left, right = st.columns([1.2, 1])
with left:
    st.subheader("Trade-off Scatter (Spend vs Expected DOS Post)")
    fig = px.scatter(df, x="estimated_spend", y="expected_dos_post",
                     hover_data=["sku","category","vendor_name","confidence","risk_flags"],
                     size="estimated_spend")
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Top Risk Flags")
    flags = df["risk_flags"].fillna("—").astype(str)
    exploded = flags.str.split("; ").explode()
    exploded = exploded[exploded != "—"]
    counts = exploded.value_counts().head(10).reset_index()
    counts.columns = ["risk_flag","count"]
    fig2 = px.bar(counts, x="risk_flag", y="count")
    st.plotly_chart(fig2, use_container_width=True)

st.subheader("Recommendations (Actionable)")
show_cols = [
    "sku","category","vendor_name","vendor_type","dos_pre",
    "recommended_order_units","estimated_spend","expected_dos_post",
    "confidence","risk_flags","why",
    "tradeoff_service_risk_reduction_est","tradeoff_spoilage_risk_increase_est","tradeoff_working_capital_exposure"
]
st.dataframe(df[show_cols].head(60), use_container_width=True, height=520)

st.divider()

st.subheader("Save a Decision Log (Interview Artifact)")
note = st.text_input("Decision note (optional)", value="Prepared replenishment plan for director review.")
if st.button("Save decision log to reports/decision_log.csv"):
    out = df.copy()
    out.insert(0, "saved_at", datetime.now().isoformat(timespec="seconds"))
    out.insert(1, "island", island)
    out.insert(2, "target_dos", float(target_dos))
    out.insert(3, "cash_budget", float(cash_budget))
    out.insert(4, "note", note)
    out_path = REPORTS / "decision_log.csv"
    out.to_csv(out_path, index=False)
    st.success(f"Saved: {out_path}")

st.caption("Tip: run `python src/export_excel.py` to generate an Excel decision pack after saving the log.")
