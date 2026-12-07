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
        return X


class WinterWeight(BaseEstimator, TransformerMixin):
    """Training rows from older winters count less than rows from this winter."""

    def __init__(self, history_weight=0.25):
        self.history_weight = history_weight

    def fit(self, X, y=None):
        return self

    def fit_transform(self, X, y=None):
        tw = pd.to_numeric(X["this_winter"], errors="coerce").fillna(0)
        w = np.where(tw == 1, 1.0, self.history_weight)
        return X.assign(row_weight=w)

    def transform(self, X):
        return X.assign(row_weight=1.0)


pipeline = Pipeline([
    ("persist", SnowPersistence()),
    ("weight", WinterWeight(history_weight=0.25)),
    ("model", get_model("tabpfn", sample_weight_column="row_weight")),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="weight_this_winter",
    description=(
        "Keeps the snow clues from 004 and makes rows from older winters count only a quarter as much as "
        "rows from this winter when the model learns. Each winter behaves a bit differently (this winter is "
        "much less snowy so far), so leaning on this winter's own rows should fit the coming week better."
    ),
    based_on="004_snow_persistence_features",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
