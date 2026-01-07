import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Dict

@dataclass
class ScenarioConfig:
    name: str
    demand_multiplier: float
    promo_uplift_multiplier: float
    lead_time_multiplier: float
    spoilage_penalty_multiplier: float
    cash_constraint_multiplier: float

SCENARIOS = {
    "Base": ScenarioConfig("Base", 1.00, 1.00, 1.00, 1.00, 1.00),
    "Upside Demand": ScenarioConfig("Upside Demand", 1.15, 1.10, 1.00, 1.00, 1.00),
    "Downside Demand": ScenarioConfig("Downside Demand", 0.88, 0.90, 1.00, 1.00, 1.00),
    "Lead Time Risk": ScenarioConfig("Lead Time Risk", 1.00, 1.00, 1.25, 1.00, 1.00),
    "Spoilage Sensitive": ScenarioConfig("Spoilage Sensitive", 1.00, 1.00, 1.00, 1.35, 1.00),
    "Cash Tight": ScenarioConfig("Cash Tight", 1.00, 1.00, 1.00, 1.00, 0.75),
}

def estimate_volatility(demand_history: pd.DataFrame, sku: str) -> float:
    d = demand_history[demand_history["sku"] == sku].copy()
    if d.empty:
        return 0.22
    x = d["units_sold"].astype(float)
    mean = float(x.mean())
    if mean <= 0:
        return 0.25
    cv = float(x.std() / mean)
    return float(np.clip(cv, 0.08, 0.60))

def promo_uplift_for_category(promos: pd.DataFrame, category: str) -> float:
    if promos.empty:
        return 0.0
    p = promos[promos["category"] == category].copy()
    if p.empty:
        return 0.0
    uplift = float(p["forecast_uplift_pct"].astype(float).mean())
    return uplift / 100.0

def recommend_order_qty(row_inv: pd.Series, sku_row: pd.Series, vendor_row: pd.Series,
                        demand_history: pd.DataFrame, promos: pd.DataFrame,
                        scenario: ScenarioConfig,
                        target_dos: float = 5.0,
                        service_floor_dos: float = 3.0,
                        cash_budget: float = 25000.0) -> Dict:
    sku = str(sku_row["sku"])
    category = str(sku_row["category"])

    on_hand = float(row_inv["on_hand_units"])
    avg_daily = float(row_inv["avg_daily_demand_units"])
    dos = float(row_inv["days_of_supply"])
    near_expiry_units = float(row_inv["near_expiry_units"])
    near_expiry_value = float(row_inv["near_expiry_value"])

    base_cost = float(sku_row["base_cost"])
    shelf_life = float(sku_row["shelf_life_days"])
    vendor_type = str(sku_row["vendor_type"])
    lt_mean = float(vendor_row["lead_time_mean_days"])
    lt_sd = float(vendor_row["lead_time_sd_days"])

    cv = estimate_volatility(demand_history, sku)
    uplift = promo_uplift_for_category(promos, category)
    uplift_adj = uplift * scenario.promo_uplift_multiplier

    demand_adj = avg_daily * scenario.demand_multiplier * (1 + uplift_adj)

    lt_risk = (lt_sd / max(0.25, lt_mean)) * scenario.lead_time_multiplier
    buffer_days = float(np.clip((1.2 * cv + 0.8 * lt_risk) * (2.0 if vendor_type=="Mainland" else 1.2), 0.5, 6.0))

    target = float(np.clip(target_dos + buffer_days, service_floor_dos, 14.0))

    spoilage_pressure = (near_expiry_units / max(1.0, on_hand + 1.0)) + (1.0 / max(3.0, shelf_life))
    spoilage_penalty = scenario.spoilage_penalty_multiplier * spoilage_pressure

    target_units = target * demand_adj
    gap_units = max(0.0, target_units - on_hand)

    adj_gap_units = gap_units * float(np.clip(1.0 - 0.55 * spoilage_penalty, 0.35, 1.0))

    max_units_by_cash = (cash_budget * scenario.cash_constraint_multiplier) / max(0.01, base_cost)
    order_units = int(min(adj_gap_units, max_units_by_cash))

    if dos < service_floor_dos:
        min_cover = max(0.0, (service_floor_dos - dos) * demand_adj)
        order_units = int(max(order_units, min_cover))

    spend = float(order_units * base_cost)
    expected_dos_post = float((on_hand + order_units) / max(0.01, demand_adj))

    risk_flags = []
    if vendor_type == "Mainland":
        risk_flags.append("Mainland lead-time exposure")
    if lt_risk > 0.35:
        risk_flags.append("Lead-time variability elevated")
    if uplift > 0.15:
        risk_flags.append("Promo uplift meaningful")
    if spoilage_pressure > 0.22:
        risk_flags.append("Spoilage / near-expiry pressure")
    if spend > cash_budget * 0.33:
        risk_flags.append("High working-capital draw")

    conf = "High"
    if cv > 0.35 or lt_risk > 0.5:
        conf = "Medium"
    if cv > 0.5 and lt_risk > 0.6:
        conf = "Low"

    why = [
        f"Target DOS={target:.1f} (base {target_dos:.1f} + buffer {buffer_days:.1f})",
        f"Demand adj={demand_adj:.1f}/day (scenario {scenario.name}, promo uplift {uplift_adj*100:.1f}%)",
        f"Spoilage pressure={spoilage_pressure:.2f} (scenario penalty {scenario.spoilage_penalty_multiplier:.2f})",
        f"Cash cap units≈{max_units_by_cash:.0f} (budget ${cash_budget:,.0f})",
    ]

    tradeoffs = {
        "service_risk_reduction_est": round(float(max(0.0, (service_floor_dos - dos)) * demand_adj * base_cost * 1.6), 2),
        "spoilage_risk_increase_est": round(float(order_units * base_cost * 0.06 * spoilage_pressure), 2),
        "working_capital_exposure": round(float(spend), 2),
    }

    return {
        "sku": sku,
        "category": category,
        "vendor_id": str(vendor_row["vendor_id"]),
        "vendor_name": str(vendor_row["vendor_name"]),
        "vendor_type": vendor_type,
        "scenario": scenario.name,
        "on_hand_units": int(on_hand),
        "avg_daily_demand_units": round(demand_adj, 2),
        "dos_pre": round(dos, 2),
        "recommended_order_units": int(order_units),
        "estimated_spend": round(spend, 2),
        "expected_dos_post": round(expected_dos_post, 2),
        "confidence": conf,
        "risk_flags": "; ".join(risk_flags) if risk_flags else "—",
        "why": " | ".join(why),
        "tradeoff_service_risk_reduction_est": tradeoffs["service_risk_reduction_est"],
        "tradeoff_spoilage_risk_increase_est": tradeoffs["spoilage_risk_increase_est"],
        "tradeoff_working_capital_exposure": tradeoffs["working_capital_exposure"],
        "near_expiry_value": round(float(near_expiry_value), 2),
    }

def run_batch(inventory_today: pd.DataFrame, skus: pd.DataFrame, vendors: pd.DataFrame,
              demand_history: pd.DataFrame, promos: pd.DataFrame,
              scenario_name: str, island: str,
              target_dos: float = 5.0, cash_budget: float = 25000.0) -> pd.DataFrame:
    scenario = SCENARIOS[scenario_name]
    inv = inventory_today[inventory_today["island"] == island].copy()

    out=[]
    for _, r in inv.iterrows():
        sku = r["sku"]
        sku_row = skus[skus["skus.csv".split(".")[0]] == sku] if "skus.csv".split(".")[0] in skus.columns else skus[skus["sku"] == sku]
        sku_row = sku_row.iloc[0]
        vendor_row = vendors[vendors["vendor_id"] == sku_row["vendor_id"]].iloc[0]
        out.append(recommend_order_qty(r, sku_row, vendor_row, demand_history, promos, scenario,
                                       target_dos=target_dos, cash_budget=cash_budget))
    df = pd.DataFrame(out)
    # Sort: low confidence first, then highest spend
    conf_order = pd.Categorical(df["confidence"], categories=["Low","Medium","High"], ordered=True)
    df = df.assign(_conf=conf_order).sort_values(["_conf","estimated_spend"], ascending=[True, False]).drop(columns=["_conf"])
    return df
