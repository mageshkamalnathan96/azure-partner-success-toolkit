# Azure Partner Success Toolkit

![CI](https://github.com/mageshkamalnathan96/azure-partner-success-toolkit/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-blue) ![Streamlit](https://img.shields.io/badge/dashboard-Streamlit-FF4B4B)
![Excel](https://img.shields.io/badge/output-Excel-217346) ![pytest](https://img.shields.io/badge/tests-30%20passing-brightgreen)

A toolkit for managing **Azure partners after onboarding**. It measures **Net Revenue Retention**, scores
**partner health and churn risk**, lists **renewals** with a recommended action, finds **upsell and
cross-sell plays** with the reason for each, builds a **weighted pipeline forecast**, and creates
**QBR packs** and an **Excel account review**, ready for a business-planning call.

> Portfolio project. All 30 partners and their consumption are fictional (`data/generate_data.py`).

![Dashboard](docs/screenshots/dashboard.png)

## Sample portfolio (Nov 2026)
| Measure | Value |
|---|---:|
| Net Revenue Retention (Nov 2025 → Nov 2026) | **89.0%** |
| Gross Revenue Retention | 77.7% |
| Partners by health | 🟢 16 · 🟠 8 · 🔴 6 |
| Renewals due in 90 days | 7 |
| Upsell and cross-sell plays | 56 |
| Weighted open pipeline | $809,240 |

![NRR bridge](sample_output/charts/nrr_bridge.png)

Full sample outputs: [portfolio review](sample_output/portfolio_review.md) ·
[example QBR pack](sample_output/qbr/P112_QBR.md) · `sample_output/account_review.xlsx`.

## What it does
| Area | Details |
|---|---|
| **Retention** | NRR and GRR with an expansion / contraction / churn bridge; new partners reported separately |
| **Partner health** | 0–100 score from consumption trend, cadence-call engagement, escalations, program usage and renewal date; RAG status **with the reasons** |
| **Renewals** | Renewals due in 90 days with annual run rate and recommended action by health |
| **Plays** | Azure Backup, Azure Monitor, Azure Site Recovery and Reserved Instances / Savings Plan, triggered by each partner's service mix, with estimated value and a talking point |
| **Pipeline** | Open opportunities weighted by stage (Qualify 10% → Commit 90%), forecast by quarter, overdue opportunities flagged |
| **QBR packs** | One page per partner: agenda, scorecard, consumption chart, watch points, plays, opportunities, joint action plan |
| **Excel** | Account review workbook: NRR summary, partner health, renewals, plays, pipeline, forecast |
| **Data checks** | Unknown partners, negative consumption, opportunities without a close date or value |

The logic is explained in the [partner success playbook](docs/partner-success-playbook.md): lifecycle stages,
MBR and QBR cadence, health score weights, plays and retention formulas.

## Run it
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m data.generate_data                          # sample partners, consumption, opportunities
python -m partnerkit.cli --as-of 2026-11-30 --out reports
python -m partnerkit.cli --out reports --qbr P107     # QBR pack for one partner
streamlit run dashboard.py                            # http://localhost:8501
pytest
```

### Use your own data
Replace the three CSVs in `data/`, for example exported from a CRM or a billing report:
| File | Columns |
|---|---|
| `partners.csv` | partner_id, partner_name, segment, region, lifecycle_stage, renewal_date, last_cadence_call, open_escalations, program_usage_pct |
| `consumption.csv` | partner_id, month (YYYY-MM), service, revenue_cad |
| `opportunities.csv` | opportunity_id, partner_id, type, product, annual_value_cad, stage, close_date |

## Tests (30)
| Area | Examples |
|---|---|
| Retention | Worked NRR/GRR example (70% / 60%), NRR above 100%, new partners don't inflate NRR, 3-month trend |
| Health | Perfect partner = 100; each risk factor lowers the score and explains why; churned = 0 / RED; RAG thresholds |
| Plays | Backup and Monitor gaps; Site Recovery at $2,999 vs $3,000; reservation only for steady, non-declining, large VM spend |
| Pipeline | Won/Lost excluded, stage weighting, quarter grouping, overdue opportunities |
| End to end | Data checks, CLI outputs and Excel sheets, single-partner QBR, missing data exit code, dashboard renders |

## Project structure
```
partnerkit/     metrics (NRR, health, renewals, pipeline), plays, report (Markdown, Excel, charts), cli, config.json
dashboard.py    Streamlit dashboard
data/           sample data generator and CSVs
tests/          unit and end-to-end tests
sample_output/  example portfolio review, QBR packs, charts, Excel workbook
docs/           partner success playbook
```

## Author
**Magesh Kamalanathan** · Mississauga, ON · [LinkedIn](https://www.linkedin.com/in/magesh-kamalanathan) · [GitHub](https://github.com/mageshkamalnathan96)
