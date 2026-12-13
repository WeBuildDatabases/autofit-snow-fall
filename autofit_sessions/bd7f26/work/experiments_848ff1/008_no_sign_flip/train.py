"""Turn off random sign flips of numeric columns (keeps temperature 0.85)."""
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

PREPROCESS = [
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
]

pipeline = Pipeline([
    ("model", get_model(
        "tabpfn",
        softmax_temperature=0.85,
        inference_config={"PREPROCESS_TRANSFORMS": PREPROCESS},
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
        "By default the model randomly turns some number columns upside down (multiplies "
        "them by -1) for some of its four sub-models, to add variety. Snow depth is very "
        "lopsided (mostly 0, a few huge values) and carries most of the signal, and an "
        "upside-down version of it looks unlike anything natural. This turns the flipping "
        "off; everything else matches the temperature-0.85 run."
    ),
    based_on="007_sharper_temp085",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
