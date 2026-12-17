"""Unit tests for the pure-Python Data Science & ML Engine."""

from app.ml_engine import (
    _cross_val_ridge,
    _fit_logistic,
    _fit_ridge,
    _kmeans_cluster,
    _pearson,
    _predict_logistic,
    _predict_ridge,
)


def test_ridge_regression_learns_linear_relationship():
    X = [
        [60.0, 50.0, 55.0, 60.0],
        [70.0, 65.0, 68.0, 70.0],
        [80.0, 78.0, 80.0, 82.0],
        [90.0, 88.0, 90.0, 92.0],
        [95.0, 94.0, 95.0, 95.0],
        [52.0, 45.0, 50.0, 55.0],
        [75.0, 72.0, 74.0, 76.0],
        [85.0, 82.0, 84.0, 85.0],
        [66.0, 60.0, 62.0, 64.0],
        [88.0, 86.0, 87.0, 89.0],
    ]
    y = [0.2 * r[0] + 0.45 * r[1] + 0.2 * r[2] + 0.15 * r[3] for r in X]
    model = _fit_ridge(X, y, l2_alpha=0.5)
    assert model["r2"] > 0.92
    assert model["mae"] < 3.0

    pred_high = _predict_ridge(model, [92.0, 90.0, 92.0, 92.0])
    pred_low = _predict_ridge(model, [55.0, 48.0, 50.0, 52.0])
    assert pred_high > 85.0
    assert pred_low < 60.0

    cv = _cross_val_ridge(X, y, folds=5)
    assert cv["cv_r2"] > 0.85


def test_logistic_regression_separates_at_risk_students():
    X = [
        [92.0, 88.0, 90.0, 90.0],
        [86.0, 82.0, 84.0, 85.0],
        [80.0, 76.0, 78.0, 80.0],
        [62.0, 48.0, 55.0, 58.0],
        [55.0, 44.0, 50.0, 52.0],
        [68.0, 52.0, 58.0, 60.0],
    ]
    y = [0, 0, 0, 1, 1, 1]
    clf = _fit_logistic(X, y)
    assert clf["accuracy"] >= 0.95
    assert _predict_logistic(clf, [94.0, 90.0, 92.0, 91.0]) < 0.25
    assert _predict_logistic(clf, [54.0, 42.0, 48.0, 50.0]) > 0.75


def test_kmeans_clusters_ordered_by_strength():
    X = [
        [95.0, 92.0, 94.0, 95.0],
        [91.0, 89.0, 90.0, 92.0],
        [82.0, 78.0, 80.0, 80.0],
        [79.0, 75.0, 77.0, 78.0],
        [70.0, 65.0, 68.0, 72.0],
        [68.0, 63.0, 66.0, 70.0],
        [54.0, 46.0, 50.0, 52.0],
        [50.0, 42.0, 48.0, 49.0],
    ]
    ranked_labels, names, summaries = _kmeans_cluster(X, k=4)
    assert len(summaries) == 4
    assert summaries[0]["label"] == "High Achievers"
    assert summaries[-1]["label"] == "At-Risk / Needs Support"
    assert names[0] == "High Achievers"
    assert names[-1] == "At-Risk / Needs Support"
    assert ranked_labels[0] == 0


def test_pearson_correlation():
    assert _pearson([1, 2, 3, 4], [2, 4, 6, 8]) == 1.0
    assert _pearson([1, 2, 3, 4], [8, 6, 4, 2]) == -1.0
    assert _pearson([5, 5, 5], [1, 2, 3]) == 0.0
