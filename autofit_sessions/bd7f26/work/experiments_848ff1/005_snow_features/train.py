"""Snow-persistence domain features."""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model


class SnowFeatures(BaseEstimator, TransformerMixin):
    """Row-wise features about snow already on the ground and melt/accumulation."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = X.copy()
        lag7 = pd.to_numeric(X["snwd_lag7"], errors="coerce")
        lag8 = pd.to_numeric(X["snwd_lag8"], errors="coerce")
        lag11 = pd.to_numeric(X["snwd_lag11"], errors="coerce")
        mx = pd.to_numeric(X["snwd_max_7d"], errors="coerce")
        snow = pd.to_numeric(X["snow_7d"], errors="coerce")
        prcp = pd.to_numeric(X["prcp_7d"], errors="coerce")
        frost = pd.to_numeric(X["frost_days_7d"], errors="coerce")
        tobs = pd.to_numeric(X["tmin_obs_7d"], errors="coerce")
        X["depth_minus_25"] = lag7 - 25.0
        X["max_minus_25"] = mx - 25.0
        X["depth_trend_4d"] = lag7 - lag11
        X["depth_trend_1d"] = lag7 - lag8
        X["depth_drop_from_max"] = mx - lag7
        X["snow_share_of_prcp"] = snow / prcp.where(prcp > 0)
        X["warm_day_share"] = 1.0 - frost / tobs.where(tobs > 0)
        ang = np.arctan2(X["doy_sin"].astype(float), X["doy_cos"].astype(float))
        X["winter_day"] = (np.round((ang / (2 * np.pi) * 365.25) % 365.25) - 182) % 365
        return X


pipeline = Pipeline([
    ("snow", SnowFeatures()),
    ("model", get_model("tabpfn")),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="snow_features",
    description=(
        "Adds a few ready-made weather clues: how far the snow depth 7 days earlier was "
        "above or below the 25 mm line, whether the snow depth was growing or shrinking, "
        "how much it had melted from its recent peak, what share of the precipitation fell "
        "as snow, what share of days stayed above freezing, and the day of the winter as "
        "one number. Snow on the ground tends to stay, so these clues spell out the "
        "persistence and melting signals the model would otherwise have to work out itself."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
