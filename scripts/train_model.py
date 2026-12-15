"""Predict next year's top-1% members and write evaluation tables to output/.

Trains on 2008 features -> 2009 label and tests out of time on 2009 -> 2010.
Run scripts/run_analysis.py first; it builds the model_features table.

Usage: python scripts/train_model.py
"""
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
SEED = 2008

COST = ["paid_ip", "paid_op", "paid_carrier", "paid_total"]
FEATURES = COST + [
    "part_a_months", "part_b_months", "has_esrd",
    "has_alzheimers", "has_chf", "has_ckd", "has_cancer", "has_copd",
    "has_depression", "has_diabetes", "has_ihd", "has_osteoporosis",
    "has_ra_oa", "has_stroke_tia", "chronic_cnt",
    "ip_stays", "ip_days", "op_claims",
]


def matrix(df: pd.DataFrame) -> np.ndarray:
    """Model inputs: log-scaled cost and utilization, everything else as is."""
    x = df[FEATURES].astype(float).copy()
    for col in COST + ["ip_days", "op_claims"]:
        x[col] = np.log1p(x[col].clip(lower=0))
    return x.to_numpy()


def evaluate(name: str, score: np.ndarray, test: pd.DataFrame) -> dict:
    """Ranking metrics, plus what a plan gets by flagging the top-scored 1%, including lift."""
    y = test["top1pct_next_year"].to_numpy(dtype=bool)
    cost = test["paid_total_next_year"].to_numpy(dtype=float)
    k = int(np.ceil(0.01 * len(test)))
    # Stable sort with member_id order as the tiebreak, so results repeat.
    flagged = np.argsort(-score, kind="stable")[:k]
    return {
        "model": name,
        "test_members": len(test),
        "positives": int(y.sum()),
        "roc_auc": round(roc_auc_score(y, score), 3),
        "avg_precision": round(average_precision_score(y, score), 3),
        "flagged_top1pct": k,
        "precision_at_1pct": round(y[flagged].mean(), 3),
        # Lift: precision among flagged members over the base rate, i.e. how many
        # times better than picking members at random.
        "lift_at_1pct": round(y[flagged].mean() / y.mean(), 1),
        "recall_at_1pct": round(y[flagged].sum() / y.sum(), 3),
        "next_yr_cost_share_flagged_pct": round(100 * cost[flagged].sum() / cost.sum(), 1),
    }


def split(con) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return train (2008 base), test (2009 base), and the unlabeled rows."""
    df = con.execute("SELECT * FROM model_features ORDER BY base_year, member_id").fetchdf()
    unlabeled = df[df["top1pct_next_year"].isna()]
    df = df.dropna(subset=["top1pct_next_year"]).reset_index(drop=True)
    df["top1pct_next_year"] = df["top1pct_next_year"].astype(bool)
    train = df[df["base_year"] == 2008].reset_index(drop=True)
    test = df[df["base_year"] == 2009].reset_index(drop=True)
    return train, test, unlabeled


def run(con, out_dir: Path = OUT_DIR) -> pd.DataFrame:
    train, test, unlabeled = split(con)
    x_train, x_test = matrix(train), matrix(test)
    y_train = train["top1pct_next_year"].to_numpy()

    logit = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0))
    logit.fit(x_train, y_train)
    gbm = HistGradientBoostingClassifier(
        learning_rate=0.05, max_iter=300, max_leaf_nodes=15, min_samples_leaf=50,
        l2_regularization=1.0, early_stopping=True, validation_fraction=0.2,
        random_state=SEED,
    )
    gbm.fit(x_train, y_train)

    results = pd.DataFrame([
        evaluate("Baseline: prior-year cost", test["paid_total"].to_numpy(float), test),
        evaluate("Baseline: chronic-condition count",
                 test["chronic_cnt"].to_numpy(float) + test["paid_total"].rank(pct=True).to_numpy() / 10,
                 test),
        evaluate("Logistic regression", logit.predict_proba(x_test)[:, 1], test),
        evaluate("Gradient boosting", gbm.predict_proba(x_test)[:, 1], test),
    ])
    results.insert(1, "train", f"2008->2009 ({len(train):,} members, {int(y_train.sum())} positives)")
    results.insert(2, "test", "2009->2010, out of time")

    imp = permutation_importance(
        gbm, x_test, test["top1pct_next_year"].to_numpy(), scoring="average_precision",
        n_repeats=5, random_state=SEED,
    )
    importance = (
        pd.DataFrame({"feature": FEATURES,
                      "avg_precision_drop": imp.importances_mean.round(4),
                      "std": imp.importances_std.round(4)})
        .sort_values("avg_precision_drop", ascending=False, kind="stable")
        .reset_index(drop=True)
    )

    excluded = (
        unlabeled.groupby("base_year")
        .agg(not_enrolled_next_yr=("member_id", "size"),
             died_base_year=("died_base_year", lambda s: int(s.fillna(False).sum())),
             top1pct_base_year=("top1pct_base_year", "sum"))
        .reset_index()
    )

    out_dir.mkdir(exist_ok=True)
    results.to_csv(out_dir / "07_high_cost_model_metrics.csv", index=False)
    importance.to_csv(out_dir / "07_high_cost_model_importance.csv", index=False)
    excluded.to_csv(out_dir / "07_high_cost_model_excluded.csv", index=False)
    return results


def main():
    con = duckdb.connect(str(ROOT / "claims.duckdb"), read_only=True)
    try:
        results = run(con)
    finally:
        con.close()
    print(results.drop(columns=["train", "test"]).to_string(index=False))


if __name__ == "__main__":
    main()
