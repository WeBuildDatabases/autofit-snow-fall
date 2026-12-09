"""Turn off clipping of extreme values (they are real here)."""
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

pipeline = Pipeline([
    ("model", get_model("tabpfn", inference_config={"OUTLIER_REMOVAL_STD": None})),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="no_outlier_clip",
    description=(
        "Same as the baseline, but the model no longer cuts off very large values. Here the extremes are "
        "real, not typing errors: snow depths over 5 m in the mountains, and stations whose last snow-depth "
        "reading is years old (days_since_snwd up to ~2,470). Keeping them exact lets the model tell deep "
        "snow and stale readings apart from ordinary rows."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
