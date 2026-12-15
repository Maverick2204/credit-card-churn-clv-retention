"""Holdout design for slide 5: how many customers per arm to detect the assumed save rate (two-proportion test)."""
import math

from scipy.stats import norm

from src.common import load_config, load_results, save_results


def n_per_arm(p_control, p_treat, alpha=0.05, power=0.8):
    """Normal-approximation sample size per arm for a two-sided test of two churn rates."""
    z = norm.ppf(1 - alpha / 2) + norm.ppf(power)
    return math.ceil(z ** 2 * (p_control * (1 - p_control) + p_treat * (1 - p_treat)) / (p_control - p_treat) ** 2)


def main():
    cfg = load_config()
    s = cfg["campaign"]["save_rate"]
    p0 = load_results()["targeting"]["value_based_profile"]["avg_churn_prob"]  # expected churn of the list, untreated
    rows = {f"save_rate_{x:.2f}": {"control_churn": p0, "treated_churn": round(p0 * (1 - x), 4),
                                   "n_per_arm": n_per_arm(p0, p0 * (1 - x))} for x in (0.1, s, 0.3)}
    res = {"alpha": 0.05, "power": 0.8, "by_save_rate": rows}
    save_results("holdout", res)
    print(res)


if __name__ == "__main__":
    main()
