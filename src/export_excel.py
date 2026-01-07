import pandas as pd
from pathlib import Path
from datetime import datetime

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data" / "processed"
REPORTS = BASE / "reports"
REPORTS.mkdir(parents=True, exist_ok=True)

def main():
    log_path = REPORTS / "decision_log.csv"
    if not log_path.exists():
        raise FileNotFoundError("No reports/decision_log.csv found. Save a log from the Streamlit app first.")

    decision_log = pd.read_csv(log_path)
    inv = pd.read_csv(DATA / "inventory_today.csv")
    skus = pd.read_csv(DATA / "skus.csv")
    vendors = pd.read_csv(DATA / "vendors.csv")
    promos = pd.read_csv(DATA / "promotions_upcoming.csv")

    out_file = REPORTS / f"Replenishment_Decision_Pack_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    with pd.ExcelWriter(out_file, engine="openpyxl") as writer:
        decision_log.to_excel(writer, sheet_name="Decision_Log", index=False)
        inv.to_excel(writer, sheet_name="Inventory_Today", index=False)
        skus.to_excel(writer, sheet_name="SKUs", index=False)
        vendors.to_excel(writer, sheet_name="Vendors", index=False)
        promos.to_excel(writer, sheet_name="Promos_Upcoming", index=False)

    print(f"Wrote: {out_file}")

if __name__ == "__main__":
    main()
