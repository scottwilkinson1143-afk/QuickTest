"""Optional reference stockout model (needs scikit-learn). Gives realistic expectations for Qlik Predict."""
import os


def run(data_dir):
    try:
        import numpy as np
        import pandas as pd
        from sklearn.ensemble import HistGradientBoostingClassifier
        from sklearn.inspection import permutation_importance
        from sklearn.metrics import roc_auc_score
    except ImportError:
        return None
    d = pd.read_csv(os.path.join(data_dir, "ml_stockout_training.csv"))
    y = (d.stockout_next_7d == "Yes").astype(int)
    drop = ["row_id", "snapshot_date", "store_id", "product_id", "oos_days_next_7d", "stockout_next_7d"]
    X = d.drop(columns=drop)
    cats = [c for c in X.columns if not pd.api.types.is_numeric_dtype(X[c])]
    for c in cats:
        X[c] = X[c].astype("category")
    tr = (pd.to_datetime(d.snapshot_date) < "2026-04-01").to_numpy()
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, categorical_features="from_dtype", random_state=0)
    m.fit(X[tr], y[tr])
    auc = roc_auc_score(y[~tr], m.predict_proba(X[~tr])[:, 1])
    idx = np.random.default_rng(0).choice(np.where(~tr)[0], min(15000, (~tr).sum()), replace=False)
    pi = permutation_importance(m, X.iloc[idx], y.iloc[idx], scoring="roc_auc", n_repeats=3, random_state=0)
    drivers = list(pd.Series(pi.importances_mean, X.columns).sort_values(ascending=False).index[:7])
    s = pd.read_csv(os.path.join(data_dir, "ml_stockout_scoring.csv"))
    Xs = s[X.columns].copy()
    for c in cats:
        Xs[c] = pd.Categorical(Xs[c], categories=X[c].cat.categories)
    s["p"] = m.predict_proba(Xs)[:, 1]
    pr = pd.read_csv(os.path.join(os.path.dirname(data_dir.rstrip("/\\")), "data", "dim_product.csv")) \
        if not os.path.exists(os.path.join(data_dir, "dim_product.csv")) else pd.read_csv(os.path.join(data_dir, "dim_product.csv"))
    top = s.merge(pr[["product_id", "product_name"]]).groupby("product_name").p.mean().sort_values(ascending=False)
    fmt = s.groupby("store_format").p.mean()
    return dict(auc=float(auc), drivers=[x.replace("_", " ") for x in drivers],
                top_products=list(top.index[:5]), top_scores=[float(v) for v in top.values[:5]],
                express_vs_large=float(fmt.get("Express", 0) / max(fmt.get("Large", 1e-9), 1e-9)),
                positive_rate=float(y.mean()))
