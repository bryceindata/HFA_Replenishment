# Buyer Replenishment Decision Simulator (Executive-Ready)

**Purpose:** Demonstrate **decision judgment** — not just buyer execution — in a perishable, high-velocity environment.

> **Executive question:** “Given uncertainty, what is the best buying decision — and why?”

---

## Emphasis: Why this repo is different

| Existing HFA Buyer II Repo | This Replenishment Simulator Repo |
|---|---|
| Shows daily execution | **Shows decision judgment** |
| Operational excellence | **Strategic thinking** |
| “I can run the desk.” | **“I can be trusted.”** |

Executives care about **defensible trade-offs**, not just activity.

---

## What it does

For each SKU / category / island, it recommends **order quantity** under:
- Demand volatility (base / upside / downside)
- Promo uplift uncertainty
- Lead-time variability (local vs mainland)
- Spoilage exposure (shelf-life + near-expiry)
- Working-capital constraint

Outputs:
- Recommendation
- “Why” (assumptions)
- Trade-offs (Service vs Spoilage vs Cash)
- Confidence + risk flags
- Next actions

---

## Quick Start

Generate dummy data:
```bash
python src/generate_dummy_data.py
```

Run the executive simulator:
```bash
cd streamlit_app
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Save a decision log in the app, then export an Excel decision pack:
```bash
python src/export_excel.py
```

All data is synthetic and safe for public GitHub.
