"""ARR 锚点 → 状态空间趋势估计 → 曲线 + 置信带 + 实时外推参数。输出 data/derived/arr.json。

方法（docs/arr-methodology.md，ADR-008）：每家公司取 run_rate_arr 锚点，在 log 空间用
**阻尼局部趋势模型**（damped local linear trend）做 Kalman 滤波 + RTS 平滑：

    状态   ℓ = ln ARR，g = 瞬时对数增速（/年）
    演化   dℓ = g·dt；dg = −λ·g·dt + √q·dW      （增速会变，且随时间向 0 回落）
    观测   ln 锚点 = ℓ + ε，ε ~ N(0, (s·r)²)    （r 按锚点可信度：一手 1.0，媒体引述 1.6）

和旧的「全历史一条参数曲线」相比：增速本身是随时间演化的状态，最近几个锚点说了算；
曲线自然穿过锚点附近（不再需要 ADR-007 的水平校准）；外推的增速按 λ 逐步衰减，
置信带由状态协方差自然张开。超参数 (λ, q, s) 在网格上用**多步长滚动起点回测**选：
从每个起点出发预测之后 BACKTEST_HORIZON_DAYS 天内的全部锚点（页面真正展示的就是这种外推），
近期目标权重高；误差在最优 3% 以内的配置全部入选、等权集成（误差曲面很平，单挑一个会让
估算随新锚点在配置间来回跳）。

third_party_est / projected_rev / reported_rev 缺省仅作展示散点，不入估计——第三方面板估算
（YipitData 之类）与公司披露的运行率往往不是同一个口径，混进来会出鬼图。例外：已按公司披露
校准过的第三方估算可显式写 in_fit: true 入估计，观测噪声放大到 2.5 倍（ADR-009）。
"""

from __future__ import annotations

import datetime as dt
import itertools
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import yaml

from scripts.lib import status, store
from scripts.lib.schema import SchemaError

SOURCE = "arr"
ANCHORS_PATH = store.DATA / "manual" / "arr_anchors.yml"
OUT_PATH = store.DATA / "derived" / "arr.json"
MODEL_NAME = "damped_trend"

VALID_METRICS = {"run_rate_arr", "third_party_est", "projected_rev", "reported_rev"}
MIN_FIT_ANCHORS = 3
EXTRAPOLATE_DAYS = 120      # 外推窗口（页面虚线区）＝回测验证过的最远距离，没验证过的不画
SANE_MOM_RANGE = (-0.5, 1.0)  # implied MoM 合理区间（-50% ~ +100%/月）
MAX_BAND_RATIO = 3.0        # 置信带宽于此倍数即不再画（见 _trim_unsupported）
YEAR_DAYS = 365.25
DAYS_PER_MONTH = 30.44
Z95 = 1.96

# 超参数网格。λ：增速回落速度（/年，0＝不阻尼，6≈增速半衰期 1.4 个月）；
# q：增速扩散强度（/年³，越大增速变得越快）；s：一手锚点的观测噪声（log 空间）。
LAMBDA_GRID = (0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 6.0)
Q_GRID = (0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0)
S_GRID = (0.02, 0.04, 0.06, 0.1)
OBS_SCALE = {"confident": 1.0, "likely": 1.6}   # 观测噪声倍数（缺省按 likely）
THIRD_PARTY_OBS_SCALE = 2.5                     # in_fit 的第三方估算：比媒体引述更不可信（ADR-009）
BACKTEST_HORIZON_DAYS = EXTRAPOLATE_DAYS  # 多步长回测：每个起点预测之后这么多天内的锚点
HALF_LIFE_DAYS = 120.0       # 回测目标的近期权重半衰期
PARSIMONY_TOL = 0.03         # 回测误差在最优 3% 以内即视为打平，全部入选等权集成
CALIB_RANGE = (0.5, 3.0)     # 置信带校准系数（回测标准化误差的 RMS）上下限：带子太宽也要收窄
G_PRIOR_SD = 3.0             # 初始增速先验标准差（/年；e³≈20 倍/年，近乎无信息）
REPORT_TOP_N = 5             # candidates 里列出回测最好的前 N 组配置


def _days(date_str: str, epoch: dt.date) -> float:
    return (dt.date.fromisoformat(date_str) - epoch).days


def load_anchors(path: Path = ANCHORS_PATH) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    anchors = data.get("anchors") or []
    for a in anchors:
        for key in ("company", "date", "value_usd", "metric", "source_url"):
            if not a.get(key):
                raise SchemaError(f"锚点缺字段 {key}: {a}")
        if a["metric"] not in VALID_METRICS:
            raise SchemaError(f"非法口径 metric={a['metric']!r}（允许 {sorted(VALID_METRICS)}）")
        if a["value_usd"] <= 0:
            raise SchemaError(f"value_usd 必须为正: {a}")
        if "in_fit" in a and (a["metric"] != "third_party_est" or not isinstance(a["in_fit"], bool)):
            raise SchemaError(f"in_fit 只能用于 third_party_est，且必须是布尔值: {a}")
        dt.date.fromisoformat(str(a["date"]))  # 日期格式即刻校验
    return anchors


def _enters_fit(a: dict) -> bool:
    return a["metric"] == "run_rate_arr" or (a["metric"] == "third_party_est" and a.get("in_fit") is True)


def _obs_scale(a: dict) -> float:
    if a["metric"] == "third_party_est":
        return THIRD_PARTY_OBS_SCALE
    return OBS_SCALE.get(a.get("confidence"), OBS_SCALE["likely"])


def _weights(t: np.ndarray) -> np.ndarray:
    """回测目标的近期权重：以最后一个锚点为基准，按半衰期指数衰减。"""
    return np.power(0.5, (t[-1] - t) / HALF_LIFE_DAYS)


# ---------------- 状态空间模型 ----------------

class Trend:
    """阻尼局部趋势模型的一组超参数。状态 x = [ℓ, g]，t 以天计、g 以 /年计。"""

    def __init__(self, lam: float, q: float, s: float):
        self.lam, self.q, self.s = float(lam), float(q), float(s)

    def transition(self, days: float) -> tuple[np.ndarray, np.ndarray]:
        d = max(float(days), 0.0) / YEAR_DAYS
        lam = self.lam
        if lam * d > 1e-6:
            # 增速是 OU 过程（向 0 回落），水平是它的积分；Q 为该线性 SDE 在 d 年内的精确协方差
            e, e2 = math.exp(-lam * d), math.exp(-2 * lam * d)
            a, b = (1 - e) / lam, (1 - e2) / (2 * lam)
            F = np.array([[1.0, a], [0.0, e]])
            Q = self.q * np.array([[(d - 2 * a + b) / lam**2, (a - b) / lam],
                                   [(a - b) / lam, b]])
        else:
            # λ→0 极限：积分布朗运动
            F = np.array([[1.0, d], [0.0, 1.0]])
            Q = self.q * np.array([[d**3 / 3, d**2 / 2], [d**2 / 2, d]])
        return F, Q

    def run(self, t: np.ndarray, ly: np.ndarray, r: np.ndarray,
            grid: np.ndarray | None = None, smooth: bool = False) -> dict:
        """Kalman 滤波（可选 RTS 平滑）。grid 为额外的无观测时点（画曲线用）。

        返回 times / 每点的 (x, P) 以及每个锚点的一步预测 (mean, var)。
        """
        obs = {}
        for i, ti in enumerate(t):
            obs.setdefault(float(ti), []).append(i)
        times = sorted(set(map(float, t)) | set(map(float, grid if grid is not None else [])))
        times = [tt for tt in times if tt >= t[0]]

        x = np.array([ly[0], 0.0])
        P = np.diag([1.0, G_PRIOR_SD**2])        # 首个观测会把水平钉住
        xs_f, Ps_f, xs_p, Ps_p, Fs = [], [], [], [], []
        preds = {}
        prev = times[0]
        for tt in times:
            F, Q = self.transition(tt - prev)
            x = F @ x
            P = F @ P @ F.T + Q
            xs_p.append(x.copy()); Ps_p.append(P.copy()); Fs.append(F)
            for i in obs.get(tt, []):
                R = (self.s * r[i]) ** 2
                S = P[0, 0] + R
                preds[i] = (float(x[0]), float(S))
                K = P[:, 0] / S
                x = x + K * (ly[i] - x[0])
                P = P - np.outer(K, P[0, :])
                P = (P + P.T) / 2
            xs_f.append(x.copy()); Ps_f.append(P.copy())
            prev = tt

        xs, Ps = xs_f, Ps_f
        if smooth:  # Rauch–Tung–Striebel 反向平滑
            xs, Ps = [None] * len(times), [None] * len(times)
            xs[-1], Ps[-1] = xs_f[-1], Ps_f[-1]
            for k in range(len(times) - 2, -1, -1):
                C = Ps_f[k] @ Fs[k + 1].T @ np.linalg.pinv(Ps_p[k + 1])
                xs[k] = xs_f[k] + C @ (xs[k + 1] - xs_p[k + 1])
                Ps[k] = Ps_f[k] + C @ (Ps[k + 1] - Ps_p[k + 1]) @ C.T
        return {"times": times, "x": xs, "P": Ps, "preds": preds,
                "x_last": xs_f[-1], "P_last": Ps_f[-1]}

    def forecast(self, x: np.ndarray, P: np.ndarray, days: float) -> tuple[np.ndarray, np.ndarray]:
        F, Q = self.transition(days)
        return F @ x, F @ P @ F.T + Q


def _mom(g_per_year: float) -> float:
    return math.exp(g_per_year / YEAR_DAYS * DAYS_PER_MONTH) - 1


def _backtest_pairs(t: np.ndarray):
    """多步长滚动起点：(起点 i, 目标 j)，j 在 i 之后 BACKTEST_HORIZON_DAYS 天内。"""
    for i in range(MIN_FIT_ANCHORS - 1, len(t) - 1):
        for j in range(i + 1, len(t)):
            if t[j] - t[i] > BACKTEST_HORIZON_DAYS:
                break
            if t[j] > t[i]:
                yield i, j


def backtest(model: Trend, t: np.ndarray, ly: np.ndarray, r: np.ndarray) -> tuple[float | None, float]:
    """返回 (加权 RMSE[log], 标准化误差 RMS)。排不出任何一折时 RMSE 为 None。"""
    w = _weights(t)
    num = den = z2 = 0.0
    for i in sorted({i for i, _ in _backtest_pairs(t)}):
        fit = model.run(t[: i + 1], ly[: i + 1], r[: i + 1])
        for _, j in (p for p in _backtest_pairs(t) if p[0] == i):
            xm, Pm = model.forecast(fit["x_last"], fit["P_last"], t[j] - t[i])
            err = ly[j] - xm[0]
            var = Pm[0, 0] + (model.s * r[j]) ** 2
            num += w[j] * err**2
            z2 += w[j] * err**2 / var
            den += w[j]
    if den == 0:
        return None, 1.0
    return math.sqrt(num / den), math.sqrt(z2 / den)


def baseline_backtest(t: np.ndarray, ly: np.ndarray) -> float | None:
    """对照组（ADR-008 之前的做法）：全历史近期加权对数线性拟合，从最近锚点出发按该增速外推。"""
    w_all = _weights(t)
    num = den = 0.0
    for i, j in _backtest_pairs(t):
        tt, yy = t[: i + 1], ly[: i + 1]
        w = _weights(tt)
        A = np.vstack([np.ones_like(tt), tt]).T * np.sqrt(w)[:, None]
        beta, *_ = np.linalg.lstsq(A, yy * np.sqrt(w), rcond=None)
        err = ly[j] - (ly[i] + beta[1] * (t[j] - t[i]))
        num += w_all[j] * err**2
        den += w_all[j]
    return math.sqrt(num / den) if den else None


def _mix(means: list[float], variances: list[float]) -> tuple[float, float]:
    """等权混合：均值取平均，方差＝组内方差均值 + 组间均值的方差。"""
    m = float(np.mean(means))
    return m, float(np.mean(variances) + np.var(means))


def ensemble_backtest(models: list[Trend], t: np.ndarray, ly: np.ndarray,
                      r: np.ndarray) -> tuple[float | None, float]:
    """集成预测（成员等权混合）的多步长回测：(加权 RMSE[log], 标准化误差 RMS)。"""
    w = _weights(t)
    pairs = list(_backtest_pairs(t))
    if not pairs:
        return None, 1.0
    num = den = z2 = 0.0
    for i in sorted({i for i, _ in pairs}):
        fits = [m.run(t[: i + 1], ly[: i + 1], r[: i + 1]) for m in models]
        for _, j in (p for p in pairs if p[0] == i):
            outs = [m.forecast(f["x_last"], f["P_last"], t[j] - t[i]) for m, f in zip(models, fits)]
            mean, var = _mix([x[0] for x, _ in outs],
                             [P[0, 0] + (m.s * r[j]) ** 2 for m, (_, P) in zip(models, outs)])
            err = ly[j] - mean
            num += w[j] * err**2
            z2 += w[j] * err**2 / var
            den += w[j]
    return math.sqrt(num / den), math.sqrt(z2 / den)


def select_models(t: np.ndarray, ly: np.ndarray, r: np.ndarray) -> tuple[list[Trend], dict, list[dict]]:
    """网格搜索 (λ, q, s)，回测误差在最优 PARSIMONY_TOL 以内的配置全部入选、等权集成。

    误差曲面很平（前几名常只差 1%），单挑一个会让今日估算随一个新锚点在配置之间来回跳；
    集成既稳又把「超参数本身不确定」算进置信带。排不出回测折（锚点太少）时只用最平滑的
    一组：数据不够就别追噪声。implied MoM 超出 SANE_MOM_RANGE 的配置出局，全出局即报错。
    """
    rows = []
    for lam, q, s in itertools.product(LAMBDA_GRID, Q_GRID, S_GRID):
        m = Trend(lam, q, s)
        mom = _mom(float(m.run(t, ly, r)["x_last"][1]))
        if not (SANE_MOM_RANGE[0] <= mom <= SANE_MOM_RANGE[1]):
            continue
        rmse, _ = backtest(m, t, ly, r)
        rows.append({"model": m, "rmse": rmse, "mom": mom})
    if not rows:
        raise SchemaError("无可用配置：所有超参数下的 implied MoM 都超出合理区间，检查锚点")

    if rows[0]["rmse"] is None:
        chosen = [min(rows, key=lambda row: (row["model"].q, row["model"].lam, -row["model"].s))]
        ranked = chosen
    else:
        ranked = sorted(rows, key=lambda row: row["rmse"])
        floor = ranked[0]["rmse"]
        chosen = [row for row in ranked if row["rmse"] <= floor * (1 + PARSIMONY_TOL)]

    models = [row["model"] for row in chosen]
    rmse, z = ensemble_backtest(models, t, ly, r)
    report = [
        {"model": MODEL_NAME, "lambda": row["model"].lam, "q": row["model"].q, "s_obs": row["model"].s,
         "backtest_rmse_log": None if row["rmse"] is None else round(row["rmse"], 4),
         "mom_implied": round(row["mom"], 4), "selected": row in chosen}
        for row in ranked[: max(REPORT_TOP_N, len(chosen))]
    ]
    info = {"backtest_rmse_log": rmse,
            "calibration": min(max(z, CALIB_RANGE[0]), CALIB_RANGE[1])}
    return models, info, report


def _trim_unsupported(half: np.ndarray, grid: np.ndarray, t_last: float) -> int:
    """曲线从哪一格开始画：截掉早期「置信带已经宽到没意义」的一段，返回起始下标。"""
    ok = half <= math.log(MAX_BAND_RATIO)
    ok &= grid <= t_last                       # 外推区不参与判定，只裁前段
    if not ok.any():
        return 0
    return int(np.argmax(ok))


def fit_company(anchors: list[dict], today: dt.date) -> dict:
    """对单公司入拟合的锚点（run_rate_arr + in_fit 的第三方估算）选超参数集成、滤波平滑、外推。"""
    fit_pts = sorted((a for a in anchors if _enters_fit(a)), key=lambda a: str(a["date"]))
    disclosed = [a for a in fit_pts if a["metric"] == "run_rate_arr"]
    if len(disclosed) < MIN_FIT_ANCHORS:
        raise SchemaError(f"run_rate_arr 锚点不足 {MIN_FIT_ANCHORS} 个（{len(disclosed)}）")

    epoch = dt.date.fromisoformat(str(fit_pts[0]["date"]))
    last_anchor_date = dt.date.fromisoformat(str(fit_pts[-1]["date"]))
    t = np.array([_days(str(a["date"]), epoch) for a in fit_pts], dtype=float)
    ly = np.log([float(a["value_usd"]) for a in fit_pts])
    r = np.array([_obs_scale(a) for a in fit_pts])

    models, info, candidates = select_models(t, ly, r)
    calib = info["calibration"]
    t_last = float(t[-1])
    t_now = float(_days(today.isoformat(), epoch))

    # 周频格点：首锚点 → 今日 + 外推窗口
    days = []
    day = epoch
    end = today + dt.timedelta(days=EXTRAPOLATE_DAYS)
    while day <= end:
        days.append(day)
        day += dt.timedelta(days=7)
    grid = np.array([(d - epoch).days for d in days], dtype=float)
    # 要取值的时点：格点 + 最后锚点 + 今天；锚点区间内取平滑值，之后从最后锚点的状态外推
    points = sorted(set(map(float, grid)) | {t_last, max(t_now, t_last)})

    per_model = []   # 每个成员：{时点: (ln y 均值, 方差, 增速 g)}
    for m in models:
        sm = m.run(t, ly, r, grid=grid[grid <= t_last], smooth=True)
        at = {tt: (x, P) for tt, x, P in zip(sm["times"], sm["x"], sm["P"])}
        vals = {}
        for tt in points:
            x, P = at[tt] if tt <= t_last else m.forecast(sm["x_last"], sm["P_last"], tt - t_last)
            vals[tt] = (float(x[0]), float(P[0, 0]), float(x[1]))
        per_model.append(vals)

    def mixed(tt: float) -> tuple[float, float, float]:
        mean, var = _mix([v[tt][0] for v in per_model], [v[tt][1] for v in per_model])
        return mean, var, float(np.mean([v[tt][2] for v in per_model]))

    def point(date: dt.date, tt: float, extrapolated: bool) -> dict:
        mean, var, _ = mixed(tt)
        h = Z95 * calib * math.sqrt(max(var, 0.0))
        return {"date": date.isoformat(), "fitted": round(math.exp(mean)),
                "lo": round(math.exp(mean - h)), "hi": round(math.exp(mean + h)),
                "extrapolated": extrapolated}

    series = [point(d, float(g), d > last_anchor_date) for d, g in zip(days, grid)]
    half = np.array([math.log(p["hi"] / p["fitted"]) for p in series])
    series = series[_trim_unsupported(half, grid, t_last):]
    # 外推段起点 = 最后锚点处的状态估计（实线与虚线在此相接）
    idx = next((i for i, p in enumerate(series) if p["extrapolated"]), len(series))
    series.insert(idx, point(last_anchor_date, t_last, True))

    lvl_last, _, g_last = mixed(t_last)
    lvl_now, _, g_now = mixed(max(t_now, t_last))   # g 为 /年
    arr_now = math.exp(lvl_now)
    mom = _mom(g_now)
    baseline = baseline_backtest(t, ly)
    return {
        "fit": {
            "model": MODEL_NAME,
            "ensemble": [{"lambda": m.lam, "q": m.q, "s_obs": m.s} for m in models],
            "k_per_day": g_now / YEAR_DAYS,
            "mom_implied": round(mom, 4),
            "mom_at_last_anchor": round(_mom(g_last), 4),
            "backtest_rmse_log": None if info["backtest_rmse_log"] is None else round(info["backtest_rmse_log"], 4),
            "baseline_backtest_rmse_log": None if baseline is None else round(baseline, 4),
            "band_calibration": round(calib, 3),
            "n_anchors": len(fit_pts),
            "epoch": epoch.isoformat(),
            "last_anchor_date": last_anchor_date.isoformat(),
            "last_anchor_value": fit_pts[-1]["value_usd"],
            "fitted_at_last_anchor": round(math.exp(lvl_last)),
            # 最近一次公司披露：页面「距最近披露 N 天」只认它，第三方估算不算披露
            "last_disclosed_date": str(disclosed[-1]["date"]),
            "last_disclosed_value": disclosed[-1]["value_usd"],
            "candidates": candidates,
        },
        "realtime": {
            "arr_at_build": round(arr_now),
            "usd_per_hour": round(arr_now * (math.exp(g_now / (YEAR_DAYS * 24)) - 1)),
            "mom_implied": round(mom, 4),
        },
        "anchors": [
            {**{key: a[key] for key in ("date", "value_usd", "metric", "source_url")},
             "note": a.get("note", "")}
            for a in sorted(anchors, key=lambda a: str(a["date"]))
        ],
        "series": series,
    }


def main() -> int:
    today = store.utc_now().date()
    try:
        anchors = load_anchors()
        companies = sorted({a["company"] for a in anchors})
        out = {
            "generated_at": store.utc_now().isoformat(timespec="seconds"),
            "build_date": today.isoformat(),
            "model": MODEL_NAME,
            "backtest_horizon_days": BACKTEST_HORIZON_DAYS,
            "companies": {
                c: fit_company([a for a in anchors if a["company"] == c], today)
                for c in companies
            },
        }
    except Exception as exc:  # noqa: BLE001
        status.record(SOURCE, ok=False, error=f"{type(exc).__name__}: {exc}")
        print(f"[{SOURCE}] FAILED: {exc}", file=sys.stderr)
        return 1

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    status.record(SOURCE, ok=True)
    for c, d in out["companies"].items():
        rt, fit = d["realtime"], d["fit"]
        ens = fit["ensemble"]
        print(
            f"[{SOURCE}] {c}: ARR≈${rt['arr_at_build']/1e9:.1f}B "
            f"(+${rt['usd_per_hour']:,}/hr, MoM {rt['mom_implied']:+.1%}；最后锚点处 {fit['mom_at_last_anchor']:+.1%}) "
            f"| 集成 {len(ens)} 组（λ {sorted({e['lambda'] for e in ens})}）| 回测 {fit['backtest_rmse_log']}"
            f"（旧法 {fit['baseline_backtest_rmse_log']}）| 最后锚点 拟合 "
            f"{fit['fitted_at_last_anchor']/1e9:.1f}B vs 锚点值 {fit['last_anchor_value']/1e9:.1f}B"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
