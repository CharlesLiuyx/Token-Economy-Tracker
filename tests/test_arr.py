import datetime as dt
import math

import pytest

from scripts.derive import arr
from scripts.lib.schema import SchemaError


def _mk(date, value, metric="run_rate_arr", company="acme"):
    return {
        "company": company,
        "date": date,
        "value_usd": value,
        "metric": metric,
        "source_url": "https://example.com",
    }


def _synth(shape_fn, n=8, step=60, start=dt.date(2025, 1, 1)):
    return [
        _mk((start + dt.timedelta(days=step * i)).isoformat(), round(shape_fn(step * i)))
        for i in range(n)
    ]


def synth_exponential(k_per_day=0.01, n=8, v0=1e9, start=dt.date(2025, 1, 1)):
    return _synth(lambda d: v0 * math.exp(k_per_day * d), n=n, start=start)


def test_fit_recovers_growth_rate():
    anchors = synth_exponential(k_per_day=0.01)
    out = arr.fit_company(anchors, today=dt.date(2026, 3, 1))
    truth = math.exp(0.01 * 30.44) - 1
    assert out["fit"]["mom_at_last_anchor"] == pytest.approx(truth, rel=0.1)
    assert out["fit"]["model"] == arr.MODEL_NAME


def test_fitted_curve_passes_anchors():
    anchors = synth_exponential()
    out = arr.fit_company(anchors, today=dt.date(2026, 7, 1))
    by_date = {p["date"]: p for p in out["series"]}
    last = anchors[-1]
    # 周频序列未必正好落在锚点日，取拟合函数口径：容差 10%
    near = min(by_date.values(), key=lambda p: abs(dt.date.fromisoformat(p["date"]) - dt.date.fromisoformat(last["date"])))
    assert near["fitted"] == pytest.approx(last["value_usd"], rel=0.1)


def test_extrapolation_marked():
    anchors = synth_exponential()
    out = arr.fit_company(anchors, today=dt.date(2026, 7, 1))
    flags = [p["extrapolated"] for p in out["series"]]
    assert flags[0] is False and flags[-1] is True


@pytest.mark.parametrize("metric", ["projected_rev", "reported_rev", "third_party_est"])
def test_non_run_rate_metrics_excluded_from_fit(metric):
    anchors = synth_exponential()
    # 加一个离谱的非 run-rate 口径锚点，不应影响拟合，但要留在 anchors 里供散点展示
    polluted = anchors + [_mk("2025-06-01", 10**13, metric=metric)]
    a = arr.fit_company(anchors, today=dt.date(2026, 7, 1))
    b = arr.fit_company(polluted, today=dt.date(2026, 7, 1))
    assert a["fit"]["k_per_day"] == pytest.approx(b["fit"]["k_per_day"])
    assert b["fit"]["n_anchors"] == len(anchors)
    assert sum(x["metric"] == metric for x in b["anchors"]) == 1


def test_insufficient_anchors_rejected():
    with pytest.raises(SchemaError, match="不足"):
        arr.fit_company(synth_exponential(n=2), today=dt.date(2026, 7, 1))


def test_absurd_growth_rejected():
    crazy = [_mk("2025-01-01", 1_000_000), _mk("2025-01-10", 5_000_000), _mk("2025-01-20", 40_000_000)]
    with pytest.raises(SchemaError, match="MoM"):
        arr.fit_company(crazy, today=dt.date(2025, 2, 1))


# ---- 趋势识别：增速是随时间演化的状态，最近的锚点说了算 ----

def _decelerating(n=14, step=45):
    """瞬时增速 0.02/天 → 按 300 天时间常数衰减（越大越慢）。"""
    return _synth(lambda d: 1e9 * math.exp(0.02 * 300 * (1 - math.exp(-d / 300))), n=n, step=step)


def test_deceleration_tracked_better_than_global_fit():
    anchors = _decelerating()
    out = arr.fit_company(anchors, today=dt.date(2026, 9, 1))
    fit = out["fit"]
    d_last = 45 * 13
    truth = math.exp(0.02 * math.exp(-d_last / 300) * 30.44) - 1
    assert fit["mom_at_last_anchor"] == pytest.approx(truth, abs=0.03)
    assert fit["backtest_rmse_log"] < fit["baseline_backtest_rmse_log"]


def test_stall_not_extrapolated_as_growth():
    """一路高增长后连续两个锚点持平：今日隐含增速应明显回落，而不是沿用历史均值。"""
    anchors = synth_exponential(k_per_day=0.006, n=10)
    last = anchors[-1]["value_usd"]
    for k in (1, 2):
        d = dt.date.fromisoformat(anchors[-1]["date"]) + dt.timedelta(days=60)
        anchors.append(_mk(d.isoformat(), last))
    out = arr.fit_company(anchors, today=dt.date.fromisoformat(anchors[-1]["date"]) + dt.timedelta(days=10))
    early = math.exp(0.006 * 30.44) - 1
    assert out["fit"]["mom_implied"] < early * 0.6


def test_last_anchor_tracked():
    anchors = _decelerating()
    for a in anchors:
        a["confidence"] = "confident"
    fit = arr.fit_company(anchors, today=dt.date(2026, 9, 1))["fit"]
    assert fit["fitted_at_last_anchor"] == pytest.approx(fit["last_anchor_value"], rel=0.03)


def test_confident_anchor_pulls_harder():
    """同一个偏离趋势的末点：一手（confident）比媒体引述（likely）更能拉动水平估计。"""
    base = synth_exponential(k_per_day=0.006, n=10)
    off = dict(base[-1], value_usd=round(base[-1]["value_usd"] * 0.8))
    levels = {}
    for conf in ("confident", "likely"):
        anchors = base[:-1] + [dict(off, confidence=conf)]
        levels[conf] = arr.fit_company(anchors, today=dt.date(2026, 7, 1))["fit"]["fitted_at_last_anchor"]
    assert abs(levels["confident"] - off["value_usd"]) <= abs(levels["likely"] - off["value_usd"])


def test_candidates_reported_with_selection():
    out = arr.fit_company(synth_exponential(), today=dt.date(2026, 7, 1))
    fit = out["fit"]
    assert all(c["model"] == arr.MODEL_NAME for c in fit["candidates"])
    chosen = [(c["lambda"], c["q"], c["s_obs"]) for c in fit["candidates"] if c["selected"]]
    assert chosen and chosen == [(e["lambda"], e["q"], e["s_obs"]) for e in fit["ensemble"]]
    # 入选的都在最优的 PARSIMONY_TOL 以内
    best = min(c["backtest_rmse_log"] for c in fit["candidates"])
    sel = [c for c in fit["candidates"] if c["selected"]]
    assert all(c["backtest_rmse_log"] <= best * (1 + arr.PARSIMONY_TOL) + 1e-4 for c in sel)


def test_too_few_anchors_falls_back_to_smoothest():
    """排不出回测折时只用最平滑的一组配置，不让 3 个点喂出一条追噪声的曲线。"""
    out = arr.fit_company(synth_exponential(n=3), today=dt.date(2025, 8, 1))
    ens = out["fit"]["ensemble"]
    assert out["fit"]["backtest_rmse_log"] is None
    assert len(ens) == 1
    assert ens[0]["q"] == min(arr.Q_GRID) and ens[0]["lambda"] == min(arr.LAMBDA_GRID)


# ---- 外推与置信带 ----

def test_extrapolation_continuous_at_last_anchor():
    """实线与虚线在最后锚点处相接（状态估计本身贴着披露值，不再需要水平校准）。"""
    anchors = _decelerating()
    out = arr.fit_company(anchors, today=dt.date(2026, 9, 1))
    first = next(p for p in out["series"] if p["extrapolated"])
    assert first["date"] == anchors[-1]["date"]
    assert first["fitted"] == out["fit"]["fitted_at_last_anchor"]


def test_extrapolated_growth_never_accelerates():
    """外推区增速只会按 λ 回落（或不变），不会自己加速。"""
    out = arr.fit_company(_decelerating(), today=dt.date(2026, 9, 1))
    tail = [p for p in out["series"] if p["extrapolated"]][1:]
    steps = [math.log(b["fitted"] / a["fitted"]) for a, b in zip(tail, tail[1:])]
    assert all(b <= a + 1e-6 for a, b in zip(steps, steps[1:]))


def test_today_estimate_consistent_with_series():
    anchors = _decelerating()
    today = dt.date.fromisoformat(anchors[-1]["date"]) + dt.timedelta(days=30)
    out = arr.fit_company(anchors, today=today)
    near = min(out["series"], key=lambda p: abs(dt.date.fromisoformat(p["date"]) - today))
    assert out["realtime"]["arr_at_build"] == pytest.approx(near["fitted"], rel=0.05)


def test_band_widens_with_horizon():
    """置信带在外推区必须张开——恒定宽度是在撒谎。"""
    anchors = synth_exponential(k_per_day=0.008)
    # 加一点噪声，否则 sigma≈0 带宽退化
    anchors[3]["value_usd"] = round(anchors[3]["value_usd"] * 1.15)
    out = arr.fit_company(anchors, today=dt.date(2026, 7, 1))
    width = [(p["hi"] / p["fitted"], p["extrapolated"]) for p in out["series"]]
    at_last_anchor = [w for w, ext in width if not ext][-1]
    tail = [w for w, ext in width if ext]
    assert tail == sorted(tail)                    # 越往外越宽，单调
    assert tail[-1] > at_last_anchor * 1.05


def test_stable_exponential_keeps_full_history():
    """形态稳定时不该被裁——整段历史都该画出来。"""
    anchors = synth_exponential(k_per_day=0.008, n=10)
    out = arr.fit_company(anchors, today=dt.date(2027, 1, 1))
    assert out["series"][0]["date"] == anchors[0]["date"]


def test_load_anchors_validates(tmp_path):
    bad = tmp_path / "a.yml"
    bad.write_text(
        "anchors:\n- company: x\n  date: '2025-01-01'\n  value_usd: 1\n"
        "  metric: guessed_rev\n  source_url: https://e.com\n",
        encoding="utf-8",
    )
    with pytest.raises(SchemaError, match="非法口径"):
        arr.load_anchors(bad)


def test_real_anchors_file_loads():
    anchors = arr.load_anchors()
    companies = {a["company"] for a in anchors}
    assert {"anthropic", "openai"} <= companies


# ---- 已校准的第三方估算（ADR-009）----

def test_in_fit_third_party_moves_estimate_but_is_not_a_disclosure():
    base = synth_exponential(k_per_day=0.006, n=10)
    day = (dt.date.fromisoformat(base[-1]["date"]) + dt.timedelta(days=30)).isoformat()
    est = _mk(day, base[-1]["value_usd"], metric="third_party_est")
    today = dt.date.fromisoformat(day) + dt.timedelta(days=15)
    plain = arr.fit_company(base + [est], today=today)
    fitted = arr.fit_company(base + [dict(est, in_fit=True)], today=today)
    assert fitted["realtime"]["arr_at_build"] < plain["realtime"]["arr_at_build"]
    assert fitted["fit"]["last_anchor_date"] == day
    assert fitted["fit"]["last_disclosed_date"] == base[-1]["date"]
    assert fitted["fit"]["last_disclosed_value"] == base[-1]["value_usd"]


def test_in_fit_only_allowed_on_third_party(tmp_path):
    bad = tmp_path / "a.yml"
    bad.write_text(
        "anchors:\n- company: x\n  date: '2025-01-01'\n  value_usd: 1\n"
        "  metric: projected_rev\n  in_fit: true\n  source_url: https://e.com\n",
        encoding="utf-8",
    )
    with pytest.raises(SchemaError, match="in_fit"):
        arr.load_anchors(bad)
