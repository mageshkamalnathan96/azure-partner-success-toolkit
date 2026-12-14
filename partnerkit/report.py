"""Outputs: portfolio review (Markdown), per-partner QBR packs, Excel account review workbook, charts."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from partnerkit import metrics  # noqa: E402

NAVY, BLUE, GREEN, ORANGE, RED, GREY = "#1f3a5f", "#0078d4", "#2e7d32", "#e07a2e", "#b42318", "#9aa5b1"
ICON = {"GREEN": "🟢", "AMBER": "🟠", "RED": "🔴"}


def money(x: float) -> str:
    return f"-${-x:,.0f}" if x < 0 else f"${x:,.0f}"


def _style(ax, title):
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color="#1d2433")
    ax.spines[["top", "right"]].set_visible(False)


def nrr_bridge_chart(r: metrics.Retention, path: Path) -> Path:
    steps = [("Start MRR", r.start_mrr, NAVY, 0), ("Expansion", r.expansion, GREEN, r.start_mrr),
             ("Contraction", -r.contraction, ORANGE, r.start_mrr + r.expansion),
             ("Churn", -r.churn, RED, r.start_mrr + r.expansion - r.contraction),
             ("End MRR\n(existing)", r.end_mrr_existing, NAVY, 0)]
    fig, ax = plt.subplots(figsize=(8, 4))
    for i, (label, value, colour, base) in enumerate(steps):
        bottom = base + value if value < 0 else base
        ax.bar(i, abs(value) / 1000, bottom=bottom / 1000, color=colour, width=0.6)
        ax.text(i, (bottom + abs(value)) / 1000 + 3, money(value), ha="center", fontsize=9)
    ax.set_xticks(range(len(steps)), [s[0] for s in steps])
    ax.set_ylabel("Monthly recurring revenue ($000)")
    ax.set_ylim(0, (r.start_mrr + r.expansion) / 1000 * 1.15)
    _style(ax, f"Net Revenue Retention {r.nrr_pct}%  ·  Gross Revenue Retention {r.grr_pct}%")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def health_chart(health: pd.DataFrame, path: Path) -> Path:
    h = health.sort_values("health_score")
    colours = h["status"].map({"GREEN": GREEN, "AMBER": ORANGE, "RED": RED})
    fig, ax = plt.subplots(figsize=(8, 7))
    ax.barh(h["partner_name"], h["health_score"], color=colours)
    ax.axvline(75, color=GREEN, linestyle="--", alpha=0.5)
    ax.axvline(50, color=RED, linestyle="--", alpha=0.5)
    ax.set_xlim(0, 100)
    for i, (score, mrr) in enumerate(zip(h["health_score"], h["current_mrr"])):
        if mrr == 0:
            ax.text(1, i, "churned (no consumption)", va="center", fontsize=7, color=RED)
    ax.tick_params(axis="y", labelsize=8)
    ax.set_xlabel("Health score (0-100)")
    _style(ax, "Partner health")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def partner_consumption_chart(consumption: pd.DataFrame, partner_id: str, name: str, path: Path) -> Path:
    c = consumption[consumption["partner_id"] == partner_id].pivot_table(
        index="month", columns="service", values="revenue_cad", aggfunc="sum", fill_value=0)
    fig, ax = plt.subplots(figsize=(9.5, 3.6))
    ax.stackplot(range(len(c)), [c[col].to_numpy() / 1000 for col in c.columns], labels=list(c.columns), alpha=0.85)
    ax.set_xticks(range(len(c)), [m[2:] for m in c.index], fontsize=8)
    ax.set_ylabel("Azure consumption ($000/month)")
    ax.legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1))
    _style(ax, f"{name}: Azure consumption by service")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def portfolio_markdown(as_of, r, health, renewals, plays, forecast, problems) -> str:
    counts = health["status"].value_counts().to_dict()
    at_risk = health[health["status"] == "RED"]
    cross = plays[plays["type"] == "Cross-sell"]
    lines = [
        f"# Azure Partner Portfolio Review ({as_of:%B %d, %Y})",
        "",
        "## Headline numbers",
        "| Measure | Value |",
        "|---|---:|",
        f"| Net Revenue Retention (Nov 2025 → Nov 2026) | **{r.nrr_pct}%** |",
        f"| Gross Revenue Retention | {r.grr_pct}% |",
        f"| Monthly recurring revenue, existing partners | {money(r.end_mrr_existing)} (from {money(r.start_mrr)}) |",
        f"| New partner MRR this year | {money(r.new_mrr)} |",
        f"| Partners by health | 🟢 {counts.get('GREEN', 0)} · 🟠 {counts.get('AMBER', 0)} · 🔴 {counts.get('RED', 0)} |",
        f"| Renewals in next 90 days | {len(renewals)} ({money(renewals['annual_run_rate'].sum())} annual run rate) |",
        f"| Cross-sell plays identified | {len(cross)} ({money(cross['est_monthly_value_cad'].sum())}/month potential) |",
        f"| Weighted pipeline (open) | {money(forecast['weighted_forecast'].sum())} |",
        "",
        "![NRR bridge](charts/nrr_bridge.png)",
        "",
        "## Partners at risk (RED)",
        "| Partner | Score | MRR | Reasons |",
        "|---|---:|---:|---|",
        *[f"| {x.partner_name} | {x.health_score} | {money(x.current_mrr)} | {x.reasons} |" for x in at_risk.itertuples()],
        "",
        "![Partner health](charts/partner_health.png)",
        "",
        "## Renewals due in the next 90 days",
        "| Partner | Days | Annual run rate | Health | Action |",
        "|---|---:|---:|---|---|",
        *[f"| {x.partner_name} | {x.days_to_renewal} | {money(x.annual_run_rate)} | {ICON[x.status]} {x.health_score} | {x.action} |"
          for x in renewals.itertuples()],
        "",
        "## Top upsell and cross-sell plays",
        "| Partner | Play | Type | Est. $/month | Why |",
        "|---|---|---|---:|---|",
        *[f"| {x.partner_name} | {x.play} | {x.type} | {money(x.est_monthly_value_cad)} | {x.why} |"
          for x in plays.sort_values("est_monthly_value_cad", ascending=False).head(12).itertuples()],
        "",
        "## Pipeline forecast by quarter",
        "| Quarter | Opportunities | Pipeline | Weighted forecast |",
        "|---|---:|---:|---:|",
        *[f"| {x.quarter} | {x.opportunities} | {money(x.pipeline_value)} | {money(x.weighted_forecast)} |"
          for x in forecast.itertuples()],
        "",
        "Weighted forecast = annual value × stage probability (Qualify 10%, Propose 30%, Negotiate 60%, Commit 90%). "
        "**Overdue** = close date already passed: update or close these before the forecast call.",
        "",
        "## Data checks",
        *([f"- {p}" for p in problems] or ["- All checks passed."]),
    ]
    return "\n".join(lines) + "\n"


def qbr_markdown(partner: pd.Series, health_row: pd.Series, mrr_row: pd.Series, plays: pd.DataFrame,
                 opps: pd.DataFrame, chart_name: str) -> str:
    first, last = mrr_row.iloc[0], mrr_row.iloc[-1]
    yoy = (last - first) / first * 100 if first else float("nan")
    open_opps = opps[~opps["stage"].isin(["Won", "Lost"])]
    lines = [
        f"# Quarterly Business Review: {partner.partner_name}",
        f"**Partner ID:** {partner.partner_id} · **Segment:** {partner.segment} · **Region:** {partner.region} · "
        f"**Lifecycle stage:** {partner.lifecycle_stage}",
        "",
        "## Agenda",
        "1. Business update from the partner (wins, customer pipeline, hiring)",
        "2. Azure consumption and growth review",
        "3. Programs and incentives: usage and next steps",
        "4. Opportunities and joint plan for next quarter",
        "5. Open issues and escalations",
        "",
        "## Scorecard",
        "| Measure | Value |",
        "|---|---:|",
        f"| Health | {ICON[health_row.status]} {health_row.health_score}/100 |",
        f"| Current monthly Azure consumption | {money(last)} |",
        f"| Change vs 12 months ago | {'new partner' if pd.isna(yoy) else f'{yoy:+.1f}%'} |",
        f"| Last 3 months vs prior 3 months | {health_row.trend_3m_pct if not pd.isna(health_row.trend_3m_pct) else 'n/a'}% |",
        f"| Program usage | {partner.program_usage_pct}% |",
        f"| Open escalations | {partner.open_escalations} |",
        f"| Renewal date | {partner.renewal_date:%b %d, %Y} ({health_row.days_to_renewal} days) |",
        "",
        f"![Consumption]({chart_name})",
        "",
        "## Watch points",
        *([f"- {r_}" for r_ in health_row.reasons.split("; ")] if health_row.reasons else ["- None"]),
        "",
        "## Recommended plays",
        *(["| Play | Est. $/month | Why |", "|---|---:|---|"]
          + [f"| {x.play} | {money(x.est_monthly_value_cad)} | {x.why} |" for x in plays.itertuples()]
          if len(plays) else ["No plays triggered this quarter."]),
        "",
        "## Open opportunities",
        *(["| Opportunity | Type | Product | Value | Stage | Close |", "|---|---|---|---:|---|---|"]
          + [f"| {x.opportunity_id} | {x.type} | {x.product} | {money(x.annual_value_cad)} | {x.stage} | {x.close_date:%b %d, %Y} |"
             for x in open_opps.itertuples()]
          if len(open_opps) else ["None open."]),
        "",
        "## Joint action plan",
        "| Action | Owner | Due |",
        "|---|---|---|",
        "| | Partner | |",
        "| | Account manager | |",
    ]
    return "\n".join(lines) + "\n"


def excel_workbook(path: Path, r, health, renewals, plays, pipeline, forecast) -> Path:
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        pd.DataFrame([("Start MRR", r.start_mrr), ("Expansion", r.expansion), ("Contraction", -r.contraction),
                      ("Churn", -r.churn), ("End MRR (existing partners)", r.end_mrr_existing),
                      ("New partner MRR", r.new_mrr), ("Net Revenue Retention %", r.nrr_pct),
                      ("Gross Revenue Retention %", r.grr_pct)], columns=["Measure", "Value"]) \
            .to_excel(xl, sheet_name="NRR summary", index=False)
        health.to_excel(xl, sheet_name="Partner health", index=False)
        renewals.to_excel(xl, sheet_name="Renewals 90 days", index=False)
        plays.to_excel(xl, sheet_name="Upsell cross-sell", index=False)
        out = pipeline.copy()
        out["close_date"] = out["close_date"].dt.date
        out.to_excel(xl, sheet_name="Pipeline", index=False)
        forecast.to_excel(xl, sheet_name="Forecast by quarter", index=False)
        for ws in xl.book.worksheets:
            ws.freeze_panes = "A2"
            for column in ws.columns:
                width = max(len(str(c.value or "")) for c in column)
                ws.column_dimensions[column[0].column_letter].width = min(max(10, width + 2), 70)
    return path
