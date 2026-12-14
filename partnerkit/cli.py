"""Build the partner portfolio review, QBR packs and Excel workbook.

    python -m partnerkit.cli --data data --as-of 2026-11-30 --out reports
    python -m partnerkit.cli ... --qbr P107 P112     # QBR packs for chosen partners (default: all RED and AMBER)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from partnerkit import metrics, plays, report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Azure partner success toolkit")
    ap.add_argument("--data", default="data")
    ap.add_argument("--as-of", default="2026-11-30")
    ap.add_argument("--out", default="reports")
    ap.add_argument("--qbr", nargs="*", help="partner IDs for QBR packs (default: RED and AMBER partners)")
    args = ap.parse_args(argv)

    try:
        partners, consumption, opps = metrics.load(args.data)
    except FileNotFoundError as exc:
        print(f"Input problem: {exc}", file=sys.stderr)
        return 2
    problems = metrics.validate(partners, consumption, opps)
    as_of = pd.Timestamp(args.as_of)
    out = Path(args.out)
    (out / "charts").mkdir(parents=True, exist_ok=True)
    (out / "qbr").mkdir(parents=True, exist_ok=True)

    mrr = metrics.monthly_revenue(consumption)
    months = list(mrr.columns)
    r = metrics.net_revenue_retention(mrr, months[0], months[-1])
    health = metrics.health_scores(partners, mrr, as_of)
    renewals = metrics.renewals_due(health)
    found = plays.find_plays(consumption, partners)
    pipeline = metrics.weighted_pipeline(opps, as_of)
    forecast = metrics.forecast_by_quarter(pipeline)

    report.nrr_bridge_chart(r, out / "charts" / "nrr_bridge.png")
    report.health_chart(health, out / "charts" / "partner_health.png")
    (out / "portfolio_review.md").write_text(
        report.portfolio_markdown(as_of, r, health, renewals, found, forecast, problems), encoding="utf-8")
    report.excel_workbook(out / "account_review.xlsx", r, health, renewals, found, pipeline, forecast)

    qbr_ids = args.qbr if args.qbr else list(health.loc[health["status"].isin(["RED", "AMBER"]) &
                                                         (health["current_mrr"] > 0), "partner_id"])
    for pid in qbr_ids:
        if pid not in set(partners["partner_id"]):
            print(f"Skipping unknown partner {pid}", file=sys.stderr)
            continue
        p = partners.set_index("partner_id").loc[pid]
        p["partner_id"] = pid
        chart = f"{pid}_consumption.png"
        report.partner_consumption_chart(consumption, pid, p.partner_name, out / "qbr" / chart)
        md = report.qbr_markdown(p, health.set_index("partner_id").loc[pid], mrr.loc[pid],
                                 found[found["partner_id"] == pid], opps[opps["partner_id"] == pid], chart)
        (out / "qbr" / f"{pid}_QBR.md").write_text(md, encoding="utf-8")

    counts = health["status"].value_counts().to_dict()
    print(f"As of {as_of:%Y-%m-%d}: NRR {r.nrr_pct}%, GRR {r.grr_pct}%, "
          f"health G/A/R {counts.get('GREEN', 0)}/{counts.get('AMBER', 0)}/{counts.get('RED', 0)}")
    print(f"Renewals next 90 days: {len(renewals)} · plays: {len(found)} · weighted pipeline "
          f"${forecast['weighted_forecast'].sum():,.0f} · QBR packs: {len(qbr_ids)}")
    for p_ in problems:
        print(f"  data check: {p_}")
    print(f"Review: {out / 'portfolio_review.md'}  Workbook: {out / 'account_review.xlsx'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
