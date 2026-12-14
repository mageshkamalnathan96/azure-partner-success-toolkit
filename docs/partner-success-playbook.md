# Azure Partner Success Playbook

How an Azure partner account manager uses this toolkit after a partner has been onboarded.
Fictional example; the cadence and rules below are a practical template, not a vendor's official program.

## 1. Partner lifecycle and what to focus on
| Stage | Goal | Key measures | Typical actions |
|---|---|---|---|
| Onboard | Partner is set up and can transact | First order placed, programs enrolled | Welcome call, portal and billing walkthrough |
| Activate | First customers running on Azure | Consumption trend, program usage | Enablement sessions, first joint opportunities |
| Grow | Expand Azure practice | Expansion MRR, cross-sell plays won | Business plan, MBR/QBR, campaign support |
| Retain | Keep and renew the relationship | Health score, NRR/GRR, renewals | Risk reviews, renewal plan, executive sponsor |

## 2. Cadence
| Meeting | Who | Frequency | Inputs from this toolkit |
|---|---|---|---|
| Cadence call | Account manager + partner contact | Every 2–4 weeks (health score drops after 30 days without one) | Partner drill-down, open escalations |
| Monthly business review (MBR) | Partner owner, sales lead | Monthly for RED/AMBER partners | QBR pack (short form), watch points |
| Quarterly business review (QBR) | Partner leadership | Quarterly | `reports/qbr/<id>_QBR.md`, plays, opportunities |
| Forecast call | Sales manager | Weekly | Weighted pipeline, overdue opportunities |
| Renewal review | Account manager, partner exec | 90 days before renewal | Renewals list with recommended action |

## 3. Health score (0–100)
| Factor | Weight | Full points when |
|---|---:|---|
| Consumption trend (last 3 vs prior 3 months) | 30 | Growing 5% or more |
| Engagement (days since cadence call) | 20 | 30 days or less |
| Open escalations | 20 | None |
| Program usage | 15 | 100% of eligible programs used |
| Renewal proximity | 15 | More than 90 days away |

GREEN ≥ 75 · AMBER 50–74 · RED < 50. Partners with no consumption this month score 0 (churned).
Weights live in `partnerkit/config.json`.

## 4. Plays (why each one is suggested)
| Play | Trigger | Talking point |
|---|---|---|
| Azure Backup | Virtual Machines with no Backup | "Your customers' IaaS workloads are unprotected; Backup is about 10% of VM spend." |
| Azure Monitor | Virtual Machines with no Monitor | "Alerting and performance insight reduce your support load." |
| Azure Site Recovery | VM spend ≥ $3,000/month, no Site Recovery | "Disaster recovery for your larger customers." |
| Reserved Instances / Savings Plan | Steady (±10%) and non-declining VM spend ≥ $2,000/month for 6 months | "Commit for 1–3 years and cut cost by around 30%." Builds loyalty and reduces churn risk. |

## 5. Retention formulas
- **Net Revenue Retention (NRR)** = (start MRR + expansion − contraction − churn) ÷ start MRR
- **Gross Revenue Retention (GRR)** = (start MRR − contraction − churn) ÷ start MRR
- Measured on partners that were already active at the start; new partners are reported separately so
  they can't hide losses.

## 6. Renewal actions
| Health | Action |
|---|---|
| 🔴 RED | Retention plan with the partner executive before the renewal date |
| 🟠 AMBER | Renewal review meeting; fix the listed watch points first |
| 🟢 GREEN | Standard renewal; propose multi-year term or an upsell |
