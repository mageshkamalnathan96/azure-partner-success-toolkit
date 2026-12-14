"""Generate fictional Azure partner data for the toolkit.

Writes data/partners.csv, data/consumption.csv and data/opportunities.csv.
All partner names and numbers are invented. Months: Nov 2025 to Nov 2026 (13 months, so year-over-year
Net Revenue Retention can be measured).

    python -m data.generate_data
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
MONTHS = pd.period_range("2025-11", "2026-11", freq="M")
AS_OF = date(2026, 11, 30)

SERVICES = ["Virtual Machines", "Storage", "Azure Backup", "Azure Site Recovery", "Azure Monitor",
            "Azure SQL Database", "Azure Virtual Desktop", "Networking"]

NAMES = ["Lakeview IT Solutions", "Northbridge Managed Services", "Credit River Cloud", "Humber Tech Partners",
         "Port Credit Systems", "Bayview Networks", "Ridgeway Digital", "Maple Grove IT", "Trillium Cloud Works",
         "Kingsway Technology Group", "Etobicoke Data Services", "Oakville Cloud Partners", "Brampton IT Care",
         "Don Valley Systems", "Scarborough Tech Hub", "Rouge River Computing", "Milton Managed IT",
         "Halton Cloud Services", "Peel Networks", "Lakeshore Infrastructure", "Queensway IT", "Islington Systems",
         "Meadowvale Tech", "Streetsville Cloud", "Clarkson IT Partners", "Erin Mills Digital",
         "Heartland Managed Services", "Sheridan Cloud Group", "Square One Technologies", "Cooksville IT Solutions"]

STAGE_FOR_PROFILE = {"growing": "Grow", "steady": "Retain", "declining": "Retain", "churned": "Retain", "new": "Activate"}


def _profile(i: int) -> str:
    # A realistic mix: most partners grow or hold steady, some decline, two churn, three are new this year
    return (["growing"] * 11 + ["steady"] * 9 + ["declining"] * 5 + ["churned"] * 2 + ["new"] * 3)[i]


def generate(out_dir: Path = OUT, seed: int = 21) -> None:
    rng = random.Random(seed)
    partners, consumption, opps = [], [], []
    opp_id = 1000
    for i, name in enumerate(NAMES):
        pid = f"P{101 + i}"
        profile = _profile(i)
        segment = rng.choice(["SMB-focused MSP", "Mid-market MSP", "Enterprise reseller"])
        base_vm = {"SMB-focused MSP": 2500, "Mid-market MSP": 6000, "Enterprise reseller": 12000}[segment]
        base_vm *= rng.uniform(0.7, 1.3)
        # Which services the partner's customers already use (gaps = cross-sell plays)
        uses = {"Virtual Machines": True, "Storage": True, "Networking": True,
                "Azure Backup": rng.random() < 0.55, "Azure Monitor": rng.random() < 0.45,
                "Azure Site Recovery": rng.random() < 0.35, "Azure SQL Database": rng.random() < 0.5,
                "Azure Virtual Desktop": rng.random() < 0.3}
        share = {"Virtual Machines": 1.0, "Storage": 0.22, "Networking": 0.08, "Azure Backup": 0.10,
                 "Azure Monitor": 0.05, "Azure Site Recovery": 0.08, "Azure SQL Database": 0.35,
                 "Azure Virtual Desktop": 0.40}
        start_month = 4 if profile == "new" else 0
        for m_idx, month in enumerate(MONTHS):
            if m_idx < start_month:
                continue
            growth = {"growing": 1 + 0.025 * m_idx, "steady": 1 + rng.uniform(-0.02, 0.02),
                      "declining": 1 - 0.03 * m_idx, "churned": (1 - 0.06 * m_idx) if m_idx < 9 else 0,
                      "new": 0.4 + 0.1 * (m_idx - start_month)}[profile]
            for service, used in uses.items():
                if not used or growth <= 0:
                    continue
                amount = base_vm * share[service] * growth * rng.uniform(0.95, 1.05)
                consumption.append({"partner_id": pid, "month": str(month), "service": service,
                                    "revenue_cad": round(amount, 2)})

        last_call = AS_OF - timedelta(days=rng.choice([7, 14, 21, 30, 45, 60, 95]) if profile != "churned" else 120)
        renewal = AS_OF + timedelta(days=rng.randint(-10, 300))
        partners.append({
            "partner_id": pid, "partner_name": name, "segment": segment,
            "region": rng.choice(["Mississauga", "Toronto", "Brampton", "Oakville", "Markham", "Vaughan"]),
            "lifecycle_stage": STAGE_FOR_PROFILE[profile],
            "renewal_date": renewal.isoformat(),
            "last_cadence_call": last_call.isoformat(),
            "open_escalations": rng.choice([0, 0, 0, 1, 1, 2, 3]) if profile in {"declining", "churned"} else rng.choice([0, 0, 0, 0, 1]),
            "program_usage_pct": rng.choice([20, 35, 50, 65, 80, 95]) if profile != "churned" else 10,
        })

        if profile != "churned":
            for _ in range(rng.randint(1, 3)):
                opp_id += 1
                kind = rng.choice(["Upsell", "Cross-sell", "Renewal", "Cross-sell"])
                product = {"Upsell": "Virtual Machines (capacity)", "Renewal": "Azure plan renewal",
                           "Cross-sell": rng.choice(["Azure Backup", "Azure Monitor", "Azure Site Recovery",
                                                     "Azure Virtual Desktop", "Reserved Instances"])}[kind]
                stage = rng.choices(["Qualify", "Propose", "Negotiate", "Commit", "Won", "Lost"],
                                    weights=[25, 25, 20, 12, 12, 6])[0]
                close = AS_OF + timedelta(days=rng.randint(-40, 200))
                opps.append({"opportunity_id": f"OPP-{opp_id}", "partner_id": pid, "type": kind,
                             "product": product, "annual_value_cad": round(rng.uniform(4000, 60000), -2),
                             "stage": stage, "close_date": close.isoformat()})

    pd.DataFrame(partners).to_csv(out_dir / "partners.csv", index=False)
    pd.DataFrame(consumption).to_csv(out_dir / "consumption.csv", index=False)
    pd.DataFrame(opps).to_csv(out_dir / "opportunities.csv", index=False)


if __name__ == "__main__":
    generate()
    print("Wrote data/partners.csv, data/consumption.csv, data/opportunities.csv")
