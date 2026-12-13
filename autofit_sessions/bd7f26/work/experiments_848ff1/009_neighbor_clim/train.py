"""Neighbor-station snow climatology learned in fit (keeps temperature 0.85)."""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model


def _xyz(lat, lon):
    la = np.radians(np.asarray(lat, dtype=float))
    lo = np.radians(np.asarray(lon, dtype=float))
    return np.column_stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])


class NeighborClimate(BaseEstimator, TransformerMixin):
    """Mean clim_rate / elevation of the k nearest *other* stations seen in fit."""

    def __init__(self, k=5):
        self.k = k

    def fit(self, X, y=None):
        st = (X[["lat", "lon", "elev", "clim_rate"]].apply(pd.to_numeric, errors="coerce")
              .dropna(subset=["lat", "lon", "clim_rate"])
              .groupby(["lat", "lon"], as_index=False).mean())
        self.st_clim_ = st["clim_rate"].to_numpy()
        self.st_elev_ = st["elev"].to_numpy()
        self.nn_ = NearestNeighbors(n_neighbors=self.k + 1, n_jobs=-1).fit(_xyz(st["lat"], st["lon"]))
        return self

    def transform(self, X):
        X = X.copy()
        lat = pd.to_numeric(X["lat"], errors="coerce")
        lon = pd.to_numeric(X["lon"], errors="coerce")
        ok = (lat.notna() & lon.notna()).to_numpy()
        clim = np.full(len(X), np.nan)
        elev = np.full(len(X), np.nan)
        dist_km = np.full(len(X), np.nan)
        if ok.any():
            d, idx = self.nn_.kneighbors(_xyz(lat[ok], lon[ok]))
            self_match = d < 1e-9
            # drop an exact self match; otherwise drop the farthest so k remain
            keep = ~self_match
            drop_last = ~self_match.any(axis=1)
            keep[drop_last, -1] = False
            c = np.where(keep, self.st_clim_[idx], np.nan)
            e = np.where(keep, self.st_elev_[idx], np.nan)
            dd = np.where(keep, d, np.nan)
            clim[ok] = np.nanmean(c, axis=1)
            elev[ok] = np.nanmean(e, axis=1)
            dist_km[ok] = np.nanmean(dd, axis=1) * 6371.0
        X["nbr_clim_rate"] = clim
        X["elev_minus_nbr"] = pd.to_numeric(X["elev"], errors="coerce").to_numpy() - elev
        X["nbr_dist_km"] = dist_km
        return X


pipeline = Pipeline([
    ("nbr", NeighborClimate(k=5)),
    ("model", get_model("tabpfn", softmax_temperature=0.85)),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="neighbor_clim",
    description=(
        "Adds what nearby stations tell us: the average past snow rate of the 5 closest "
        "other stations, how much higher or lower this station sits than them, and how far "
        "away they are. 15% of rows have no past snow rate of their own, and snow climate "
        "changes smoothly across the map, so neighbours give a stand-in. The station list "
        "is built only from the rows the model learns from."
    ),
    based_on="007_sharper_temp085",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
