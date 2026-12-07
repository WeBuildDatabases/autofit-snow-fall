"""Snow persistence and melt features."""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model


class SnowPersistence(BaseEstimator, TransformerMixin):
    """Row-wise features about snow already on the ground and melt pressure."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = X.copy()
        num = lambda c: pd.to_numeric(X[c], errors="coerce") if c in X else pd.Series(np.nan, index=X.index)
        l7, l8, l11, mx = num("snwd_lag7"), num("snwd_lag8"), num("snwd_lag11"), num("snwd_max_7d")
        best = l7.fillna(l8).fillna(l11)
        X["snwd_latest"] = best
        X["on_ground_latest"] = (best >= 25).astype(float).where(best.notna())
        X["on_ground_max7"] = (mx >= 25).astype(float).where(mx.notna())
        X["snwd_trend_4d"] = l7 - l11
        X["snwd_trend_1d"] = l7 - l8
        tmax, tmin = num("tmax_7d"), num("tmin_7d")
        X["melt_degree_days"] = 7 * tmax.clip(lower=0)
        X["tmean_7d"] = (tmax + tmin) / 2
        X["snwd_after_melt"] = best - 3.0 * X["melt_degree_days"].fillna(0)
        X["snwd_plus_new"] = best + num("snow_7d").fillna(0)
        X["log_snwd_latest"] = np.log1p(best.clip(lower=0))
        snow, prcp = num("snow_7d"), num("prcp_7d")
        # snowfall is roughly 10x its water equivalent
        X["snow_share_of_precip"] = (snow / (10 * prcp)).where(prcp > 0).clip(upper=3)
        X["rain_7d"] = (prcp - snow / 10).clip(lower=0)
        X["rain_on_snow"] = X["rain_7d"] * (best >= 25).astype(float)
        X["warm_rain"] = prcp * (tmax > 2).astype(float).where(tmax.notna())
        X["cold_snow"] = snow * (tmax < 1).astype(float).where(tmax.notna())
        X["frost_share"] = num("frost_days_7d") / num("tmin_obs_7d").replace(0, np.nan)
        return X


pipeline = Pipeline([
    ("persist", SnowPersistence()),
    ("model", get_model("tabpfn")),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="precip_type_features",
    description=(
        "Keeps the snow clues from 004 and adds clues about what kind of weather fell last week: how much "
        "of the precipitation came as snow, how much rain fell (rain melts snow, especially on existing "
        "snow), snowfall during cold weeks, and the share of nights below freezing. These separate weeks "
        "that build snow up from weeks that wash it away."
    ),
    based_on="004_snow_persistence_features",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
