"""Tests: retention formulas, health scoring, plays, pipeline weighting, data checks, CLI and dashboard."""
from pathlib import Path

import pandas as pd
import pytest

from data.generate_data import generate
from partnerkit import cli, metrics, plays

ROOT = Path(__file__).resolve().parent.parent
AS_OF = pd.Timestamp("2026-11-30")


# ------------------------------------------------------------------ retention ----

def mrr_table(rows: dict) -> pd.DataFrame:
    return pd.DataFrame(rows, index=["start", "end"]).T.rename(columns={"start": "2025-11", "end": "2026-11"})


def test_nrr_worked_example():
    # A grows 100->130, B shrinks 100->80, C churns 100->0, D is new (0->50)
    r = metrics.net_revenue_retention(mrr_table({"A": [100, 130], "B": [100, 80], "C": [100, 0], "D": [0, 50]}),
                                      "2025-11", "2026-11")
    assert (r.start_mrr, r.expansion, r.contraction, r.churn) == (300, 30, 20, 100)
    assert r.nrr_pct == pytest.approx(70.0)      # (300 + 30 - 20 - 100) / 300
    assert r.grr_pct == pytest.approx(60.0)      # (300 - 20 - 100) / 300
    assert r.new_mrr == 50 and r.churned_partners == ["C"]


def test_nrr_above_100_when_expansion_beats_losses():
    r = metrics.net_revenue_retention(mrr_table({"A": [100, 150], "B": [100, 90]}), "2025-11", "2026-11")
    assert r.nrr_pct == 120.0 and r.grr_pct == 95.0


def test_new_partners_do_not_inflate_nrr():
    base = metrics.net_revenue_retention(mrr_table({"A": [100, 100]}), "2025-11", "2026-11")
    with_new = metrics.net_revenue_retention(mrr_table({"A": [100, 100], "N": [0, 500]}), "2025-11", "2026-11")
    assert base.nrr_pct == with_new.nrr_pct == 100.0


def test_trend_compares_last_three_months_with_prior_three():
    m = pd.DataFrame([[100, 100, 100, 110, 110, 110]], index=["A"], columns=[f"2026-0{i}" for i in range(1, 7)])
    assert metrics.consumption_trend_pct(m)["A"] == 10.0


# --------------------------------------------------------------------- health ----

def partner(**kw):
    row = {"partner_id": "A", "partner_name": "A Co", "segment": "SMB-focused MSP", "region": "Mississauga",
           "lifecycle_stage": "Grow", "renewal_date": AS_OF + pd.Timedelta(days=200),
           "last_cadence_call": AS_OF - pd.Timedelta(days=10), "open_escalations": 0, "program_usage_pct": 100}
    row.update(kw)
    return pd.DataFrame([row])


GROWING = pd.DataFrame([[100] * 3 + [110] * 3], index=["A"], columns=[f"2026-0{i}" for i in range(1, 7)])


def test_healthy_partner_scores_100():
    h = metrics.health_scores(partner(), GROWING, AS_OF).iloc[0]
    assert (h.health_score, h.status, h.reasons) == (100.0, "GREEN", "")


@pytest.mark.parametrize("kw,expected_reason", [
    ({"last_cadence_call": AS_OF - pd.Timedelta(days=45)}, "no cadence call for 45 days"),
    ({"open_escalations": 2}, "2 open escalation(s)"),
    ({"program_usage_pct": 30}, "program usage 30%"),
    ({"renewal_date": AS_OF + pd.Timedelta(days=20)}, "renewal in 20 days"),
    ({"renewal_date": AS_OF - pd.Timedelta(days=1)}, "renewal date has passed"),
])
def test_each_risk_lowers_score_and_explains_why(kw, expected_reason):
    h = metrics.health_scores(partner(**kw), GROWING, AS_OF).iloc[0]
    assert h.health_score < 100 and expected_reason in h.reasons


def test_churned_partner_is_red_with_zero_score():
    churned = GROWING.copy()
    churned.iloc[0, -1] = 0
    h = metrics.health_scores(partner(), churned, AS_OF).iloc[0]
    assert (h.health_score, h.status) == (0.0, "RED")


@pytest.mark.parametrize("score,status", [(75, "GREEN"), (74.9, "AMBER"), (50, "AMBER"), (49.9, "RED")])
def test_rag_thresholds(score, status):
    cfg = metrics.load_config()
    got = "GREEN" if score >= cfg["health_rag"]["green"] else "AMBER" if score >= cfg["health_rag"]["amber"] else "RED"
    assert got == status


def test_renewals_due_window_and_action():
    h = metrics.health_scores(pd.concat([partner(partner_id="A", renewal_date=AS_OF + pd.Timedelta(days=30)),
                                         partner(partner_id="B", renewal_date=AS_OF + pd.Timedelta(days=120))]),
                              pd.concat([GROWING, GROWING.rename(index={"A": "B"})]), AS_OF)
    due = metrics.renewals_due(h, days=90)
    assert list(due["partner_id"]) == ["A"]
    assert due["annual_run_rate"].iloc[0] == 110 * 12


# ---------------------------------------------------------------------- plays ----

def consumption_rows(pid, services: dict, months=6, vm_values=None):
    rows = []
    for i in range(months):
        month = f"2026-{i + 1:02d}"
        for service, amount in services.items():
            value = vm_values[i] if (service == "Virtual Machines" and vm_values) else amount
            rows.append({"partner_id": pid, "month": month, "service": service, "revenue_cad": value})
    return pd.DataFrame(rows)


def test_vm_without_backup_or_monitor_triggers_cross_sell():
    c = consumption_rows("A", {"Virtual Machines": 1000, "Storage": 200})
    found = plays.find_plays(c, partner())
    assert set(found["play"]) == {"Azure Backup", "Azure Monitor"}
    assert found.set_index("play").loc["Azure Backup", "est_monthly_value_cad"] == 100.0


def test_no_plays_when_services_already_used():
    c = consumption_rows("A", {"Virtual Machines": 1000, "Azure Backup": 100, "Azure Monitor": 50})
    assert plays.find_plays(c, partner()).empty


def test_site_recovery_only_for_larger_vm_spend():
    small = plays.find_plays(consumption_rows("A", {"Virtual Machines": 2999}), partner())
    large = plays.find_plays(consumption_rows("A", {"Virtual Machines": 3000}), partner())
    assert "Azure Site Recovery" not in set(small["play"])
    assert "Azure Site Recovery" in set(large["play"])


def test_reservation_play_for_steady_vm_usage():
    c = consumption_rows("A", {"Virtual Machines": 0, "Azure Backup": 1, "Azure Monitor": 1},
                         vm_values=[2500, 2550, 2480, 2520, 2500, 2530])
    found = plays.find_plays(c, partner())
    assert list(found["play"]) == ["Reserved Instances / Savings Plan"]


@pytest.mark.parametrize("vm_values", [
    [3000, 2800, 2600, 2400, 2300, 2200],    # shrinking: never ask for a long commitment
    [1000, 3000, 1500, 4000, 2000, 3500],    # too variable
    [1500] * 6,                               # too small
])
def test_no_reservation_play_when_usage_is_shrinking_variable_or_small(vm_values):
    c = consumption_rows("A", {"Virtual Machines": 0, "Azure Backup": 1, "Azure Monitor": 1}, vm_values=vm_values)
    assert "Reserved Instances / Savings Plan" not in set(plays.find_plays(c, partner())["play"])


# ------------------------------------------------------------------- pipeline ----

def test_weighted_pipeline_and_quarters():
    o = pd.DataFrame([
        ("O1", "A", "Cross-sell", "Azure Backup", 10000, "Qualify", "2027-01-15"),
        ("O2", "A", "Upsell", "VMs", 10000, "Commit", "2027-02-01"),
        ("O3", "A", "Renewal", "Plan", 10000, "Won", "2026-12-01"),
        ("O4", "A", "Renewal", "Plan", 10000, "Negotiate", "2026-11-01"),
    ], columns=["opportunity_id", "partner_id", "type", "product", "annual_value_cad", "stage", "close_date"])
    o["close_date"] = pd.to_datetime(o["close_date"])
    p = metrics.weighted_pipeline(o, AS_OF)
    assert list(p["opportunity_id"]) == ["O1", "O2", "O4"]          # Won/Lost excluded
    f = metrics.forecast_by_quarter(p).set_index("quarter")
    assert f.loc["2027Q1", "weighted_forecast"] == 10000 * 0.10 + 10000 * 0.90
    assert f.loc["Overdue", "weighted_forecast"] == 6000


# ---------------------------------------------------------------- data checks ----

def test_data_checks_catch_problems():
    p = partner()
    c = pd.DataFrame([{"partner_id": "Z", "month": "2026-01", "service": "Storage", "revenue_cad": -5}])
    o = pd.DataFrame([{"opportunity_id": "O1", "partner_id": "Q", "type": "Upsell", "product": "x",
                       "annual_value_cad": 0, "stage": "Qualify", "close_date": pd.NaT}])
    problems = " | ".join(metrics.validate(p, c, o))
    for text in ["unknown partners: ['Z']", "negative consumption", "Opportunities for unknown partners",
                 "without a close date", "zero or negative value"]:
        assert text in problems


# ------------------------------------------------------------------ end to end ----

@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    folder = tmp_path_factory.mktemp("data")
    generate(folder)
    return folder


def test_generated_data_passes_checks(dataset):
    assert metrics.validate(*metrics.load(dataset)) == []


def test_cli_end_to_end(dataset, tmp_path):
    assert cli.main(["--data", str(dataset), "--out", str(tmp_path)]) == 0
    for f in ["portfolio_review.md", "account_review.xlsx", "charts/nrr_bridge.png", "charts/partner_health.png"]:
        assert (tmp_path / f).exists(), f
    sheets = set(pd.ExcelFile(tmp_path / "account_review.xlsx").sheet_names)
    assert {"NRR summary", "Partner health", "Renewals 90 days", "Upsell cross-sell", "Pipeline"} <= sheets
    qbrs = list((tmp_path / "qbr").glob("*_QBR.md"))
    assert qbrs and "## Joint action plan" in qbrs[0].read_text()


def test_cli_single_qbr(dataset, tmp_path):
    assert cli.main(["--data", str(dataset), "--out", str(tmp_path), "--qbr", "P101"]) == 0
    assert [p.name for p in (tmp_path / "qbr").glob("*_QBR.md")] == ["P101_QBR.md"]


def test_cli_missing_data_exit_code_2(tmp_path):
    assert cli.main(["--data", str(tmp_path / "none"), "--out", str(tmp_path)]) == 2


def test_dashboard_renders():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=60).run()
    assert not at.exception
    assert len(at.metric) == 5
