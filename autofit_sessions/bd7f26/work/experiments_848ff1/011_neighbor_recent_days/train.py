"""Adds neighbors' snow share over the last 4 training days of this winter."""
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


class NeighborThisWinter(BaseEstimator, TransformerMixin):
    """Share of snow-on-ground days this winter at the k nearest *other* stations.

    Learned in fit from this winter's training rows and their labels only; the
    station's own rows are excluded so a row never sees its own label.
    """

    def __init__(self, k=10, recent_days=None, name="nbr_snow_rate_this_winter"):
        self.k = k
        self.recent_days = recent_days
        self.name = name

    def fit(self, X, y=None):
        d = X[["lat", "lon", "this_winter"]].apply(pd.to_numeric, errors="coerce")
        d["y"] = np.asarray(y, dtype=float)
        d = d[(d["this_winter"] == 1) & d["lat"].notna() & d["lon"].notna()]
        if self.recent_days is not None:
            ang = np.arctan2(pd.to_numeric(X.loc[d.index, "doy_sin"], errors="coerce"),
                             pd.to_numeric(X.loc[d.index, "doy_cos"], errors="coerce"))
            wday = (np.round((ang / (2 * np.pi) * 365.25) % 365.25) - 182) % 365
            d = d[wday >= wday.max() - (self.recent_days - 1)]
        st = d.groupby(["lat", "lon"], as_index=False).agg(rate=("y", "mean"), n=("y", "size"))
        self.st_rate_ = st["rate"].to_numpy()
        self.st_n_ = st["n"].to_numpy().astype(float)
        self.nn_ = NearestNeighbors(n_neighbors=self.k + 1, n_jobs=-1).fit(_xyz(st["lat"], st["lon"]))
        return self

    def transform(self, X):
        X = X.copy()
        lat = pd.to_numeric(X["lat"], errors="coerce")
        lon = pd.to_numeric(X["lon"], errors="coerce")
        ok = (lat.notna() & lon.notna()).to_numpy()
        rate = np.full(len(X), np.nan)
        if ok.any():
            d, idx = self.nn_.kneighbors(_xyz(lat[ok], lon[ok]))
            keep = d >= 1e-9
            keep[~(d < 1e-9).any(axis=1), -1] = False
            w = np.where(keep, self.st_n_[idx], 0.0)
            r = np.where(keep, self.st_rate_[idx], 0.0)
            rate[ok] = (w * r).sum(axis=1) / np.maximum(w.sum(axis=1), 1e-9)
        X[self.name] = rate
        return X


pipeline = Pipeline([
    ("nbr", NeighborClimate(k=5)),
    ("nbr_tw", NeighborThisWinter(k=10)),
    ("nbr_recent", NeighborThisWinter(k=10, recent_days=4, name="nbr_snow_rate_last4d")),
    ("model", get_model("tabpfn", softmax_temperature=0.85)),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="neighbor_recent_days",
    description=(
        "Keeps everything from the previous best run and adds one more clue: how often the "
        "10 closest other stations had snow on the ground during only the last 4 days of "
        "this winter that the model learns from. Snow on the ground tends to stay, so the "
        "most recent regional picture should say more about the following week than the "
        "whole-winter average. The station's own rows are still left out."
    ),
    based_on="010_neighbor_this_winter",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
