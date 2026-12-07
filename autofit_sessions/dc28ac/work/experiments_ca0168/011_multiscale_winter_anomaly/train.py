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


class RegionalWinterAnomaly(BaseEstimator, TransformerMixin):
    """How much snowier than normal nearby stations were this winter (learned in fit).

    For each 2x2 degree cell, sums (label - clim_rate) over this winter's training rows.
    A row's feature excludes its own station's rows, both at fit and at predict, so the
    feature means the same thing everywhere and never contains the row's own label.
    """

    def __init__(self, cell_deg=2.0, prior_n=30.0, tag=""):
        self.cell_deg = cell_deg
        self.prior_n = prior_n
        self.tag = tag

    def _keys(self, X):
        lat = pd.to_numeric(X["lat"], errors="coerce")
        lon = pd.to_numeric(X["lon"], errors="coerce")
        cell = (np.floor(lat / self.cell_deg).astype("Int64").astype(str) + "_"
                + np.floor(lon / self.cell_deg).astype("Int64").astype(str))
        station = lat.round(4).astype(str) + "_" + lon.round(4).astype(str)
        return cell, station

    def fit(self, X, y=None):
        cell, station = self._keys(X)
        tw = pd.to_numeric(X["this_winter"], errors="coerce").fillna(0) == 1
        clim = pd.to_numeric(X["clim_rate"], errors="coerce")
        resid = pd.Series(np.asarray(y, dtype=float), index=X.index) - clim
        ok = tw & resid.notna()
        d = pd.DataFrame({"cell": cell[ok], "station": station[ok], "r": resid[ok]})
        c = d.groupby("cell")["r"].agg(["sum", "count"])
        s = d.groupby(["cell", "station"])["r"].agg(["sum", "count"])
        self.cell_sum_ = c["sum"].to_dict()
        self.cell_n_ = c["count"].to_dict()
        self.st_sum_ = s["sum"].to_dict()
        self.st_n_ = s["count"].to_dict()
        return self

    def transform(self, X):
        X = X.copy()
        cell, station = self._keys(X)
        cs = np.array([self.cell_sum_.get(k, 0.0) for k in cell], dtype=float)
        cn = np.array([self.cell_n_.get(k, 0) for k in cell], dtype=float)
        pairs = list(zip(cell, station))
        ss = np.array([self.st_sum_.get(p, 0.0) for p in pairs], dtype=float)
        sn = np.array([self.st_n_.get(p, 0) for p in pairs], dtype=float)
        n = cn - sn
        tag = self.tag
        X[f"region_winter_anomaly{tag}"] = (cs - ss) / (n + self.prior_n)
        X[f"region_winter_n{tag}"] = n
        return X


pipeline = Pipeline([
    ("persist", SnowPersistence()),
    ("anomaly", RegionalWinterAnomaly()),
    ("anomaly_fine", RegionalWinterAnomaly(cell_deg=1.0, prior_n=15.0, tag="_1deg")),
    ("anomaly_coarse", RegionalWinterAnomaly(cell_deg=4.0, prior_n=60.0, tag="_4deg")),
    ("model", get_model("tabpfn", average_before_softmax=False)),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="multiscale_winter_anomaly",
    description=(
        "Same as 010, but the 'how unusual is this winter nearby' clue is now given at three sizes of area: "
        "about 100 km, 200 km and 400 km squares. Small squares follow local differences (mountains, lakes), "
        "large squares are steadier where few stations report; the model can lean on whichever works best."
    ),
    based_on="010_regional_winter_anomaly",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
