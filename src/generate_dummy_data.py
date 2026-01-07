import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import random

BASE = Path(__file__).resolve().parents[1]
PROCESSED = BASE / "data" / "processed"
PROCESSED.mkdir(parents=True, exist_ok=True)

np.random.seed(11)
random.seed(11)

ISLANDS = ["Oahu", "Maui", "Hawaii", "Kauai"]
CATEGORIES = ["Fresh Produce", "Dairy", "Meat", "Seafood", "Deli", "Bakery"]
VENDOR_TYPES = ["Local", "Mainland"]
CHAINS = ["Local Grocer A", "Club Chain B", "Retailer C"]

def make_vendors(n=24):
    rows=[]
    for i in range(1, n+1):
        vt = random.choice(VENDOR_TYPES)
        rows.append({
            "vendor_id": f"V{i:03d}",
            "vendor_name": f"{'Local' if vt=='Local' else 'Mainland'} Vendor {i:02d}",
            "vendor_type": vt,
            "lead_time_mean_days": round(float(np.clip(np.random.normal(1.6 if vt=='Local' else 4.2, 0.8), 0.5, 9)),2),
            "lead_time_sd_days": round(float(np.clip(np.random.normal(0.6 if vt=='Local' else 1.4, 0.4), 0.2, 3.5)),2),
            "min_order_value": int(np.clip(np.random.normal(250 if vt=='Local' else 900, 180), 50, 4000)),
            "payment_terms": random.choice(["Net 14","Net 30","Net 45"])
        })
    return pd.DataFrame(rows)

def make_skus(vendors_df, n=220):
    rows=[]
    for i in range(1, n+1):
        cat = random.choices(CATEGORIES, weights=[0.22,0.18,0.18,0.12,0.15,0.15])[0]
        v = vendors_df.sample(1).iloc[0]
        shelf = int(np.clip(np.random.normal(9 if cat in ["Dairy","Meat","Seafood"] else 14, 4), 3, 30))
        base_cost = float(np.clip(np.random.lognormal(mean=1.7, sigma=0.55), 1.1, 55))
        margin = float(np.clip(np.random.normal(0.23, 0.08), 0.08, 0.45))
        rows.append({
            "sku": f"SKU{i:04d}",
            "description": f"{cat} Item {i:04d}",
            "category": cat,
            "vendor_id": v["vendor_id"],
            "vendor_name": v["vendor_name"],
            "vendor_type": v["vendor_type"],
            "uom": random.choice(["CS","EA","LB"]),
            "shelf_life_days": shelf,
            "base_cost": round(base_cost,2),
            "target_margin_pct": round(margin,2),
            "case_pack": int(random.choice([1,6,8,10,12,24])),
        })
    return pd.DataFrame(rows)

def make_inventory_today(skus_df):
    rows=[]
    today = datetime.today().date()
    for island in ISLANDS:
        samp = skus_df.sample(140, replace=False)
        for _, r in samp.iterrows():
            dos = float(np.clip(np.random.normal(6.0, 2.6), 0.5, 22))
            daily_demand = float(np.clip(np.random.lognormal(mean=3.1, sigma=0.5), 5, 220))
            on_hand = int(max(0, dos * daily_demand))
            near_expiry_units = int(np.clip(np.random.normal(on_hand*0.08, 8), 0, on_hand))
            rows.append({
                "date": today.isoformat(),
                "island": island,
                "sku": r["sku"],
                "category": r["category"],
                "on_hand_units": on_hand,
                "avg_daily_demand_units": round(daily_demand,2),
                "days_of_supply": round(dos,2),
                "near_expiry_units": near_expiry_units,
                "near_expiry_value": round(float(near_expiry_units * r["base_cost"]),2),
            })
    return pd.DataFrame(rows)

def make_promos():
    today = datetime.today().date()
    rows=[]
    mechanics = ["Price Reduction","BOGO","Ad Feature","Display"]
    for _ in range(45):
        cat = random.choice(CATEGORIES)
        chain = random.choice(CHAINS)
        start = today + timedelta(days=int(np.random.randint(0, 25)))
        end = start + timedelta(days=int(np.random.randint(5, 10)))
        uplift = float(np.clip(np.random.normal(18, 10), 5, 60))
        rows.append({
            "promo_id": f"P{random.randint(10000,99999)}",
            "chain": chain,
            "category": cat,
            "mechanic": random.choice(mechanics),
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "forecast_uplift_pct": round(uplift,1)
        })
    return pd.DataFrame(rows)

def make_demand_history(skus_df, days=90):
    today = datetime.today().date()
    start = today - timedelta(days=days)
    dates = pd.date_range(start, today, freq="D")
    rows=[]
    for _, r in skus_df.sample(180).iterrows():
        base = float(np.clip(np.random.lognormal(mean=3.0, sigma=0.45), 6, 240))
        vol = float(np.clip(np.random.normal(0.22, 0.10), 0.08, 0.55))
        season = 1.0 + 0.10*np.sin(np.linspace(0, 2*np.pi, len(dates)))
        noise = np.random.normal(0, vol, len(dates))
        dmd = np.maximum(0, base * season * (1 + noise))
        for dt, val in zip(dates, dmd):
            rows.append({
                "date": dt.date().isoformat(),
                "sku": r["sku"],
                "category": r["category"],
                "units_sold": round(float(val), 1)
            })
    return pd.DataFrame(rows)

def main():
    vendors = make_vendors()
    skus = make_skus(vendors)
    inv = make_inventory_today(skus)
    promos = make_promos()
    hist = make_demand_history(skus)

    vendors.to_csv(PROCESSED/"vendors.csv", index=False)
    skus.to_csv(PROCESSED/"skus.csv", index=False)
    inv.to_csv(PROCESSED/"inventory_today.csv", index=False)
    promos.to_csv(PROCESSED/"promotions_upcoming.csv", index=False)
    hist.to_csv(PROCESSED/"demand_history.csv", index=False)

    print("Generated data in data/processed/")

if __name__ == "__main__":
    main()
