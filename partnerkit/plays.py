"""Upsell and cross-sell plays: simple, explainable rules based on what each partner already consumes.

Every play says WHY it was suggested, so an account manager can use it on a business-planning call.
"""
from __future__ import annotations

import pandas as pd

from partnerkit.metrics import load_config


def service_mix(consumption: pd.DataFrame, months: list[str]) -> pd.DataFrame:
    """Average monthly revenue per partner per service over the given months."""
    recent = consumption[consumption["month"].isin(months)]
    mix = recent.pivot_table(index="partner_id", columns="service", values="revenue_cad",
                             aggfunc="sum", fill_value=0.0) / len(months)
    return mix


def find_plays(consumption: pd.DataFrame, partners: pd.DataFrame, cfg: dict | None = None) -> pd.DataFrame:
    cfg = (cfg or load_config())["plays"]
    months = sorted(consumption["month"].unique())
    mix = service_mix(consumption, months[-3:])
    vm_history = consumption[(consumption["service"] == "Virtual Machines") & consumption["month"].isin(months[-6:])] \
        .pivot_table(index="partner_id", columns="month", values="revenue_cad", aggfunc="sum")
    names = dict(zip(partners["partner_id"], partners["partner_name"]))
    plays = []

    def add(pid, play, kind, value, why):
        plays.append({"partner_id": pid, "partner_name": names.get(pid, pid), "play": play, "type": kind,
                      "est_monthly_value_cad": round(value, 2), "why": why})

    for pid, row in mix.iterrows():
        vm = row.get("Virtual Machines", 0.0)
        if vm <= 0:
            continue
        if row.get("Azure Backup", 0.0) == 0:
            add(pid, "Azure Backup", "Cross-sell", vm * cfg["backup_pct_of_vm"],
                f"Runs ${vm:,.0f}/month of Virtual Machines with no Azure Backup: IaaS workloads are unprotected")
        if row.get("Azure Monitor", 0.0) == 0:
            add(pid, "Azure Monitor", "Cross-sell", vm * cfg["monitor_pct_of_vm"],
                "No Azure Monitor on Virtual Machine workloads: no alerting or performance insight for the partner")
        if row.get("Azure Site Recovery", 0.0) == 0 and vm >= cfg["site_recovery_min_vm_mrr"]:
            add(pid, "Azure Site Recovery", "Cross-sell", vm * cfg["site_recovery_pct_of_vm"],
                f"${vm:,.0f}/month of VMs with no disaster recovery plan")
        hist = vm_history.loc[pid].dropna() if pid in vm_history.index else pd.Series(dtype=float)
        if len(hist) == 6 and hist.mean() >= cfg["reservation_min_vm_mrr"]:
            variation = hist.std() / hist.mean() * 100
            trend = (hist.iloc[-3:].mean() - hist.iloc[:3].mean()) / hist.iloc[:3].mean() * 100
            # Only for steady or growing usage: never ask a shrinking partner for a 1-3 year commitment
            if variation <= cfg["reservation_max_variation_pct"] and trend >= 0:
                add(pid, "Reserved Instances / Savings Plan", "Retention",
                    hist.mean() * cfg["reservation_savings_pct"],
                    f"Steady VM usage (±{variation:.0f}% over 6 months): commit for 1-3 years to cut the partner's "
                    "cost and lock in the account (value shown = partner savings)")
    out = pd.DataFrame(plays, columns=["partner_id", "partner_name", "play", "type", "est_monthly_value_cad", "why"])
    return out.sort_values(["type", "est_monthly_value_cad"], ascending=[True, False]).reset_index(drop=True)
