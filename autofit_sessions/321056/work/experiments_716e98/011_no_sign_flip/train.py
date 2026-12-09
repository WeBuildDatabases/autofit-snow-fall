"""Default preprocessing, but without random sign flips of numeric columns."""
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

pipeline = Pipeline([
    ("model", get_model(
        "tabpfn",
        inference_config={
            "PREPROCESS_TRANSFORMS": [
                {"name": name, "categorical_name": categorical_name,
                 "append_original": False, "differentiable": False,
                 "global_transformer_name": None, "max_features_per_estimator": 2048,
                 "max_onehot_cardinality": None, "random_sign_flip_numericals": False}
                for name, categorical_name in [
                    ("none", "ordinal"),
                    ("safepower", "ordinal_shuffled"),
                    ("squashing_scaler_default", "ordinal_shuffled"),
                    ("quantile_norm", "ordinal"),
                ]
            ],
        },
    )),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="no_sign_flip",
    description=(
        "Same data and settings as the baseline, except the model no longer randomly turns some columns "
        "upside down (multiplies them by -1) to add variety. Snow depth is very lopsided (mostly 0, a few "
        "rows over 5 m) and carries most of the signal; flipping it shows the model a mirrored shape that "
        "may add noise rather than useful variety."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
