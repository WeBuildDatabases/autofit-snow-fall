"""Snow persistence features: margin over the 25 mm line, trend, melt pressure."""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model


class PersistenceFeatures(BaseEstimator, TransformerMixin):
    """Row-wise features about whether the snow already on the ground will still be there."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = X.copy()
        f = lambda c: pd.to_numeric(X[c], errors="coerce")
        l7, l8, l11, mx = f("snwd_lag7"), f("snwd_lag8"), f("snwd_lag11"), f("snwd_max_7d")
        tmax, tmin = f("tmax_7d"), f("tmin_7d")
        X["snwd_margin"] = np.log1p(l7.clip(lower=0)) - np.log1p(25.0)
        X["snwd_above_25"] = (l7 >= 25).astype(float).where(l7.notna())
        X["snwd_min_lags"] = pd.concat([l7, l8, l11], axis=1).min(axis=1)
        X["snwd_trend_4d"] = l7 - l11
        X["snwd_trend_1d"] = l7 - l8
        X["snwd_drop_from_max"] = mx - l7
        warm = tmax.clip(lower=0)
        X["warmth"] = warm
        X["tmean_7d"] = (tmax + tmin) / 2
        # how much snow there is relative to how warm it has been (melt pressure)
        X["snow_per_warmth"] = (l7 - 25) / (1.0 + warm)
        X["frost_share"] = f("frost_days_7d") / f("tmin_obs_7d").replace(0, np.nan)
        return X


pipeline = Pipeline([
    ("persist", PersistenceFeatures()),
    ("model", get_model("tabpfn")),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="persistence_feats",
    description=(
        "Adds hand-made clues about whether snow already on the ground will still be there a week "
        "later: how far the last known depth is above or below the 25 mm line, whether depth was "
        "rising or falling over the previous days, the smallest recent depth, and how warm it was "
        "(warmth melts snow), plus depth compared with warmth. Snow tends to stay, so these spell "
        "out that idea for the model directly."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
