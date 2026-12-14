"""Partner success metrics: Net Revenue Retention, partner health, renewals and pipeline forecast."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

CONFIG_FILE = Path(__file__).with_name("config.json")


def load_config(path: str | Path = CONFIG_FILE) -> dict:
    return json.loads(Path(path).read_text())


# --------------------------------------------------------------------------- data ----

def load(data_dir: str | Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    d = Path(data_dir)
    partners = pd.read_csv(d / "partners.csv", parse_dates=["renewal_date", "last_cadence_call"])
    consumption = pd.read_csv(d / "consumption.csv")
    opps = pd.read_csv(d / "opportunities.csv", parse_dates=["close_date"])
    return partners, consumption, opps


def validate(partners: pd.DataFrame, consumption: pd.DataFrame, opps: pd.DataFrame) -> list[str]:
    """Data checks before numbers go in front of a partner or a manager."""
    problems = []
    known = set(partners["partner_id"])
    if partners["partner_id"].duplicated().any():
        problems.append("Duplicate partner IDs in partners.csv")
    unknown = sorted(set(consumption["partner_id"]) - known)
    if unknown:
        problems.append(f"Consumption for unknown partners: {unknown}")
    if (consumption["revenue_cad"] < 0).any():
        problems.append(f"{int((consumption['revenue_cad'] < 0).sum())} negative consumption rows (check credits)")
    unknown_opp = sorted(set(opps["partner_id"]) - known)
    if unknown_opp:
        problems.append(f"Opportunities for unknown partners: {unknown_opp}")
    if opps["close_date"].isna().any():
        problems.append(f"{int(opps['close_date'].isna().sum())} opportunities without a close date")
    if (opps["annual_value_cad"] <= 0).any():
        problems.append("Opportunities with zero or negative value")
    return problems


def monthly_revenue(consumption: pd.DataFrame) -> pd.DataFrame:
    """Partner x month table of total Azure consumption (monthly recurring revenue, MRR)."""
    table = consumption.pivot_table(index="partner_id", columns="month", values="revenue_cad",
                                    aggfunc="sum", fill_value=0.0)
    return table.reindex(sorted(table.columns), axis=1)


# ------------------------------------------------------------------------ retention ----

@dataclass
class Retention:
    start_mrr: float
    expansion: float
    contraction: float
    churn: float
    end_mrr_existing: float
    new_mrr: float
    nrr_pct: float
    grr_pct: float
    churned_partners: list[str]


def net_revenue_retention(mrr: pd.DataFrame, start_month: str, end_month: str) -> Retention:
    """NRR = (start MRR + expansion - contraction - churn) / start MRR, for partners active in start_month.
    GRR = (start MRR - contraction - churn) / start MRR (ignores expansion, so it can never exceed 100%).
    Partners with no revenue in start_month are new business and are reported separately."""
    start = mrr[start_month]
    end = mrr[end_month]
    existing = start > 0
    s, e = start[existing], end[existing]
    change = e - s
    churned = e == 0
    expansion = float(change[change > 0].sum())
    contraction = float(-change[(change < 0) & ~churned].sum())
    churn = float(s[churned].sum())
    start_total = float(s.sum())
    nrr = (start_total + expansion - contraction - churn) / start_total * 100 if start_total else 0.0
    grr = (start_total - contraction - churn) / start_total * 100 if start_total else 0.0
    return Retention(round(start_total, 2), round(expansion, 2), round(contraction, 2), round(churn, 2),
                     round(float(e.sum()), 2), round(float(end[~existing].sum()), 2), round(nrr, 1), round(grr, 1),
                     sorted(churned[churned].index))


# --------------------------------------------------------------------------- health ----

def consumption_trend_pct(mrr: pd.DataFrame, months: int = 3) -> pd.Series:
    """% change of the last `months` months vs the `months` before them (per partner)."""
    recent = mrr.iloc[:, -months:].mean(axis=1)
    prior = mrr.iloc[:, -2 * months:-months].mean(axis=1)
    trend = (recent - prior) / prior.replace(0, pd.NA) * 100
    return trend.astype(float).round(1)


def _points(value, bands):
    """bands: list of (threshold, points), checked in order; first match wins."""
    for test, pts in bands:
        if test(value):
            return pts
    return 0


def health_scores(partners: pd.DataFrame, mrr: pd.DataFrame, as_of: pd.Timestamp, cfg: dict | None = None) -> pd.DataFrame:
    """Rule-based partner health score (0-100) with a RAG status and the reasons behind it."""
    cfg = cfg or load_config()
    w = cfg["health_weights"]
    trend = consumption_trend_pct(mrr)
    current_mrr = mrr.iloc[:, -1]
    rows = []
    for p in partners.itertuples():
        t = trend.get(p.partner_id, float("nan"))
        days_since_call = (as_of - p.last_cadence_call).days
        days_to_renewal = (p.renewal_date - as_of).days
        reasons = []

        if pd.isna(t):
            trend_pts = 0.5   # new partner, not enough history
        else:
            trend_pts = _points(t, [(lambda v: v >= 5, 1.0), (lambda v: v >= 0, 0.8), (lambda v: v >= -10, 0.4),
                                    (lambda v: True, 0.0)])
            if t < 0:
                reasons.append(f"consumption {t:+.1f}% vs prior 3 months")
        engage_pts = _points(days_since_call, [(lambda v: v <= 30, 1.0), (lambda v: v <= 60, 0.5), (lambda v: True, 0.0)])
        if days_since_call > 30:
            reasons.append(f"no cadence call for {days_since_call} days")
        esc_pts = _points(p.open_escalations, [(lambda v: v == 0, 1.0), (lambda v: v == 1, 0.6),
                                               (lambda v: v == 2, 0.3), (lambda v: True, 0.0)])
        if p.open_escalations:
            reasons.append(f"{p.open_escalations} open escalation(s)")
        program_pts = min(p.program_usage_pct, 100) / 100
        if p.program_usage_pct < 50:
            reasons.append(f"program usage {p.program_usage_pct}%")
        renewal_pts = _points(days_to_renewal, [(lambda v: v < 0, 0.0), (lambda v: v <= 30, 0.4),
                                                (lambda v: v <= 90, 0.7), (lambda v: True, 1.0)])
        if days_to_renewal < 0:
            reasons.append("renewal date has passed")
        elif days_to_renewal <= 90:
            reasons.append(f"renewal in {days_to_renewal} days")

        score = (trend_pts * w["consumption_trend"] + engage_pts * w["engagement"] + esc_pts * w["escalations"]
                 + program_pts * w["program_usage"] + renewal_pts * w["renewal"])
        score = round(score / sum(w.values()) * 100, 1)
        if current_mrr.get(p.partner_id, 0) == 0:
            score, reasons = 0.0, ["no consumption this month (churned)"] + reasons
        status = "GREEN" if score >= cfg["health_rag"]["green"] else "AMBER" if score >= cfg["health_rag"]["amber"] else "RED"
        rows.append({"partner_id": p.partner_id, "partner_name": p.partner_name, "segment": p.segment,
                     "lifecycle_stage": p.lifecycle_stage, "current_mrr": round(float(current_mrr.get(p.partner_id, 0)), 2),
                     "trend_3m_pct": t, "days_since_call": days_since_call, "open_escalations": p.open_escalations,
                     "program_usage_pct": p.program_usage_pct, "days_to_renewal": days_to_renewal,
                     "health_score": score, "status": status, "reasons": "; ".join(reasons)})
    return pd.DataFrame(rows).sort_values(["health_score", "current_mrr"], ascending=[True, False]).reset_index(drop=True)


def renewals_due(health: pd.DataFrame, days: int = 90) -> pd.DataFrame:
    due = health[(health["days_to_renewal"] <= days) & (health["current_mrr"] > 0)].copy()
    due["annual_run_rate"] = (due["current_mrr"] * 12).round(2)
    due["action"] = due["status"].map({
        "RED": "Escalate: retention plan with partner executive before renewal",
        "AMBER": "Book renewal review; address reasons listed",
        "GREEN": "Standard renewal; propose multi-year or upsell"})
    return due.sort_values("days_to_renewal")[["partner_id", "partner_name", "days_to_renewal", "annual_run_rate",
                                               "health_score", "status", "reasons", "action"]]


# ------------------------------------------------------------------------- pipeline ----

def weighted_pipeline(opps: pd.DataFrame, as_of: pd.Timestamp, cfg: dict | None = None) -> pd.DataFrame:
    """Open opportunities weighted by stage probability, grouped by close quarter."""
    cfg = cfg or load_config()
    prob = cfg["stage_probability"]
    o = opps[~opps["stage"].isin(["Won", "Lost"])].copy()
    o["probability"] = o["stage"].map(prob)
    o["weighted_value"] = (o["annual_value_cad"] * o["probability"]).round(2)
    o["quarter"] = o["close_date"].dt.to_period("Q").astype(str)
    o.loc[o["close_date"] < as_of, "quarter"] = "Overdue"
    return o


def forecast_by_quarter(pipeline: pd.DataFrame) -> pd.DataFrame:
    f = pipeline.groupby("quarter").agg(opportunities=("opportunity_id", "count"),
                                        pipeline_value=("annual_value_cad", "sum"),
                                        weighted_forecast=("weighted_value", "sum")).reset_index()
    return f.round(2)
