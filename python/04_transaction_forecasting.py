"""
04_transaction_forecasting.py
Date -> daily transaction volume -> trend & seasonality -> model comparison -> 30/60/90-day forecast

Target: daily payment ATTEMPTS (what the platform must process, success or fail), the number
that matters for capacity planning.

Training window: Jun-Nov 2026. Dec-May is excluded because the cashback campaign caused a
one-off ramp (a structural break) that will not repeat; training on it would inflate the trend.

Models compared on a 28-day hold-out (the last 4 weeks of data):
  1. Seasonal naive     - same weekday last week (the baseline any model must beat)
  2. Holt-Winters       - exponential smoothing, damped additive trend + weekly seasonality
  3. Calendar regression- OLS: trend + weekday + salary days (1-5) + month-end (26-31) + festive season
Metrics: MAE, RMSE, MAPE.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.seasonal import STL

from plot_style import INK, INK2, PAL

ROOT = Path(__file__).resolve().parents[1]
PROC, IMG, OUT = ROOT / "data" / "processed", ROOT / "images", ROOT / "outputs" / "forecasting"
OUT.mkdir(parents=True, exist_ok=True)

tx = pd.read_csv(PROC / "transactions_clean.csv", usecols=["transaction_date", "transaction_id", "is_success", "amount"],
                 parse_dates=["transaction_date"])
daily = tx.groupby("transaction_date").agg(attempts=("transaction_id", "count"),
                                           tpv=("amount", lambda s: s[tx.loc[s.index, "is_success"] == 1].sum()))
daily.index = pd.DatetimeIndex(daily.index, freq="D")

# ---------- Trend and seasonality ----------
y = daily.loc["2026-06-01":"2026-11-30", "attempts"].astype(float)
stl = STL(y, period=7, robust=True).fit()
season = pd.Series(stl.seasonal.values, index=y.index).groupby(y.index.day_name().str[:3]).mean()
season = season.reindex(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]).round(0)
season.rename("weekly_effect_attempts").to_csv(OUT / "weekly_seasonality.csv")
print("Weekly seasonal effect (attempts vs trend):", season.to_dict())

FESTIVE = ("2026-10-15", "2026-11-12")  # Navratri to Diwali; add next year's dates when forecasting into it
def calendar(idx, t0):
    d = pd.DataFrame(index=idx)
    d["t"] = (idx - t0).days
    d["dow"] = idx.day_name().str[:3]
    d["salary"] = (idx.day <= 5).astype(int)
    d["month_end"] = (idx.day >= 26).astype(int)
    d["festive"] = ((idx >= FESTIVE[0]) & (idx <= FESTIVE[1])).astype(int)
    return d

T0, H_TEST = y.index[0], 28
train, test = y[:-H_TEST], y[-H_TEST:]
FORMULA = "y ~ t + C(dow, Treatment('Wed')) + salary + month_end + festive"

f_snaive = pd.Series(np.tile(train.iloc[-7:].values, H_TEST // 7 + 1)[:H_TEST], index=test.index)
f_hw = ExponentialSmoothing(train, trend="add", damped_trend=True, seasonal="add", seasonal_periods=7).fit().forecast(H_TEST)
reg = smf.ols(FORMULA, data=calendar(train.index, T0).assign(y=train.values)).fit()
f_reg = reg.predict(calendar(test.index, T0))

def metrics(name, pred):
    e = test.values - np.asarray(pred)
    return {"model": name, "MAE": round(np.abs(e).mean(), 0), "RMSE": round(np.sqrt((e ** 2).mean()), 0),
            "MAPE_pct": round(np.mean(np.abs(e) / test.values) * 100, 2)}
comp = pd.DataFrame([metrics("Seasonal naive (same day last week)", f_snaive),
                     metrics("Holt-Winters (damped trend + weekly)", f_hw),
                     metrics("Calendar regression (OLS)", f_reg)])
comp.to_csv(OUT / "model_comparison.csv", index=False)
print("\nHold-out (last 28 days):\n", comp.to_string(index=False))
print("\nWhy the simple models miss: the festive season ends inside the test window (12 Nov), so 'same as last"
      " week' and smoothing models carry festive-level volume forward. The regression knows the calendar.")

# ---------- Refit on all data and forecast 90 days ----------
final = smf.ols(FORMULA, data=calendar(y.index, T0).assign(y=y.values)).fit()
(OUT / "regression_summary.txt").write_text(str(final.summary()))
H = 90
fidx = pd.date_range(y.index[-1] + pd.Timedelta(days=1), periods=H, freq="D")
pr = final.get_prediction(calendar(fidx, T0)).summary_frame(alpha=0.2)  # 80% prediction interval
fc = pd.DataFrame({"forecast": pr["mean"].values, "lower_80": pr["obs_ci_lower"].values,
                   "upper_80": pr["obs_ci_upper"].values}, index=fidx).round(0)

hz = []
last90 = y[-90:].sum()
for h in (30, 60, 90):
    seg = fc.iloc[:h]
    hz.append({"horizon_days": h, "period": f"{seg.index[0].date()} to {seg.index[-1].date()}",
               "forecast_attempts": int(seg.forecast.sum()), "avg_per_day": int(seg.forecast.mean()),
               "peak_day": str(seg.upper_80.idxmax().date()), "peak_day_upper_80": int(seg.upper_80.max())})
hz = pd.DataFrame(hz)
growth = fc.forecast.sum() / last90 - 1
hz.to_csv(OUT / "forecast_horizons.csv", index=False)
print("\n", hz.to_string(index=False))
print(f"\nNext 90 days vs last 90 days: {growth:+.1%} (last 90 days included the festive peak)")
print(f"Underlying trend: {final.params['t']:+.1f} attempts/day each day "
      f"(≈{final.params['t'] * 30 / y[-30:].mean():+.1%} per month on current volume)")

# Single table for Power BI: actual, back-test prediction, forecast and interval
pbi = pd.DataFrame(index=pd.date_range(daily.index[0], fidx[-1], freq="D"))
pbi["actual_attempts"] = daily.attempts
pbi.loc[test.index, "backtest_prediction"] = f_reg.round(0).values
pbi = pbi.join(fc)
pbi.index.name = "date"
pbi.to_csv(PROC / "forecast_daily.csv")

# ---------- Charts ----------
fig, ax = plt.subplots(figsize=(11, 4))
ax.plot(y.index, y.values, color=PAL[0], lw=1.3, label="Actual daily attempts")
ax.plot(test.index, f_reg.values, color=PAL[2], lw=1.6, label=f"Hold-out prediction (MAPE {comp.MAPE_pct.iloc[2]:.1f}%)")
ax.plot(fc.index, fc.forecast, color=PAL[1], lw=1.4, ls="--", label="90-day forecast")
ax.fill_between(fc.index, fc.lower_80, fc.upper_80, color=PAL[1], alpha=0.18, lw=0, label="80% interval")
ax.axvspan(pd.Timestamp(FESTIVE[0]), pd.Timestamp(FESTIVE[1]), color="#efefef", lw=0, zorder=0)
ax.text(pd.Timestamp("2026-10-16"), y.max() * 1.01, "Festive season", fontsize=8, color=INK2)
for h in (30, 60, 90):
    d = fc.index[h - 1]
    ax.axvline(d, color=INK2, lw=0.6, ls=":")
    ax.text(d, ax.get_ylim()[0] if False else y.min() * 0.92, f" {h}d", fontsize=8, color=INK2)
ax.legend(frameon=False, loc="upper left", fontsize=8, ncol=2)
ax.set_title("Daily transaction volume: actual, hold-out test and 30/60/90-day forecast")
fig.tight_layout(); fig.savefig(IMG / "forecasting.png"); plt.close(fig)

fig, ax = plt.subplots(3, 1, figsize=(10, 6), sharex=True)
ax[0].plot(y.index, y.values, color=PAL[0], lw=1); ax[0].set_title("Observed daily attempts")
ax[1].plot(y.index, stl.trend, color=PAL[0], lw=1.5); ax[1].set_title("Trend (STL)")
ax[2].plot(y.index, stl.seasonal, color=PAL[0], lw=1); ax[2].set_title("Weekly seasonality (STL)")
fig.tight_layout(); fig.savefig(IMG / "forecast_decomposition.png"); plt.close(fig)
print("charts written")
