import numpy as np
import pandas as pd
import pytest

from src.clv import annuity_factor, clv
from src.common import ID_COL, RAW, TARGET, feature_columns, load_config, load_data
from src.stress import break_even_save_rate
from src.targeting import budget_mask, evaluate, expected_gain, top_share_mask, value_based_mask


def test_naive_bayes_columns_are_dropped():
    raw = pd.read_csv(RAW, nrows=5).columns
    assert sum(c.startswith("Naive_Bayes_Classifier") for c in raw) == 2  # they exist in the raw file...
    assert not any(c.startswith("Naive_Bayes") for c in load_data().columns)  # ...and are gone after loading


@pytest.mark.parametrize("with_behaviour", [True, False])
def test_no_id_or_target_in_features(with_behaviour):
    cfg = load_config()
    feats = feature_columns(load_data(), cfg, with_behaviour)
    assert ID_COL not in feats and TARGET not in feats and "Attrition_Flag" not in feats
    assert not any(c.startswith("Naive_Bayes") for c in feats)
    assert set(cfg["model"]["behaviour_features"]) <= set(feats) if with_behaviour else \
        not set(cfg["model"]["behaviour_features"]) & set(feats)


# Hand-checked example: save rate 20%, offer cost $25.
#   A: p=0.5, CLV=1000 -> gain 0.5*0.2*1000 - 25 = 75   (target)
#   B: p=0.1, CLV=1000 -> gain 0.1*0.2*1000 - 25 = -5   (skip: low risk)
#   C: p=0.8, CLV=100  -> gain 0.8*0.2*100  - 25 = -9   (skip: high risk but low value)
P, CLV, S, COST = np.array([0.5, 0.1, 0.8]), np.array([1000.0, 1000.0, 100.0]), 0.2, 25


def test_expected_gain_by_hand():
    assert np.allclose(expected_gain(P, CLV, S, COST), [75, -5, -9])


def test_value_based_targets_only_positive_gain():
    m = value_based_mask(P, CLV, S, COST)
    assert m.tolist() == [True, False, False]
    r = evaluate("vb", m, P, CLV, S, COST)
    assert (r["customers_targeted"], r["cost_usd"], r["value_saved_usd"], r["net_return_usd"]) == (1, 25, 100, 75)
    assert r["roi"] == pytest.approx(3.0)


def test_top_share_picks_riskiest_even_if_unprofitable():
    m = top_share_mask(P, 1 / 3)
    assert m.tolist() == [False, False, True]
    r = evaluate("top", m, P, CLV, S, COST)
    assert r["net_return_usd"] == pytest.approx(-9) and r["roi"] == pytest.approx(-0.36)


def test_blanket_and_no_campaign():
    r = evaluate("all", np.ones(3, bool), P, CLV, S, COST)
    assert r["cost_usd"] == 75 and r["value_saved_usd"] == pytest.approx(100 + 20 + 16)
    assert evaluate("none", np.zeros(3, bool), P, CLV, S, COST)["net_return_usd"] == 0


def test_budget_never_funds_negative_gain_or_overspends():
    assert budget_mask(P, CLV, S, COST, budget=1000).tolist() == [True, False, False]  # money left, but no more gain > 0
    assert budget_mask(P, CLV, S, COST, budget=10).sum() == 0  # cannot afford one offer
    gain = expected_gain(np.array([0.5, 0.6, 0.4]), np.full(3, 1000.0), S, COST)  # 75, 95, 55
    assert budget_mask(np.array([0.5, 0.6, 0.4]), np.full(3, 1000.0), S, COST, budget=50).tolist() == [True, True, False]
    assert gain.tolist() == pytest.approx([75, 95, 55])


def test_break_even_save_rate():
    # Customer A alone: value saved = s * 0.5 * 1000 = cost 25  ->  s = 0.05
    assert break_even_save_rate(P, CLV, np.array([True, False, False]), COST) == pytest.approx(0.05)


def test_clv_by_hand():
    c = {"interchange_rate": 0.02, "net_interest_margin": 0.10, "annual_servicing_cost": 50,
         "discount_rate": 0.10, "horizon_years": 3}
    # margin = 0.02*10000 + 0.10*1000 - 50 = 250; annuity = 1/1.1 + 1/1.21 + 1/1.331 = 2.486852
    assert annuity_factor(0.10, 3) == pytest.approx(2.486852, abs=1e-6)
    assert clv(10000, 1000, c) == pytest.approx(250 * 2.486852, abs=1e-3)
    assert clv(10000, 1000, c, margin_mult=0.8) == pytest.approx((0.8 * 300 - 50) * 2.486852, abs=1e-3)
