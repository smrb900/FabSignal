import numpy as np
import pandas as pd
import pytest
from fabsignal.core import load, limits, partitions, preprocess, metrics, threshold


def test_archive_integrity(tmp_path):
    path = tmp_path / "bad.zip"
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="checksum"):
        load(path)


def test_alignment_and_split():
    x, m = load()
    assert x.shape == (1567, 590)
    assert m.fail.sum() == 104
    assert m.set_index("record").loc[3, "fail"] == 1
    a, b, c = partitions(m.time)
    assert m.time.iloc[a].max() < m.time.iloc[b].min()
    assert m.time.iloc[b].max() < m.time.iloc[c].min()
    assert sum(len(x.iloc[s]) for s in (a, b, c)) == len(x)


def test_tied_boundary():
    assert partitions(pd.Series([0,1,2,3,4,5,5,6,7,8]))[0].stop == 5


def test_filter_and_median_frozen():
    x = pd.DataFrame({"keep": [1, np.nan, 3, 5, 999], "flat": [2]*4+[0],
                      "sparse": [np.nan]*3+[1, 2]})
    cols, pipe = preprocess(x.iloc[:4])
    assert list(pipe.get_feature_names_out()) == ["keep"]
    assert pipe[0].statistics_[0] == 3
    assert pipe.transform(x[cols])[-1, 0] > 100


def test_limits_ignore_gaps():
    low, mean, high = limits(pd.Series([1., 3., np.nan, 11.]))
    assert mean == 5
    assert high == pytest.approx(5 + 6/1.128)
    assert low == pytest.approx(5 - 6/1.128)
    with pytest.raises(ValueError):
        limits(pd.Series([3., 3.]))


def test_failure_positive_and_cutoff():
    y = np.array([0, 1, 1, 0])
    s = np.array([.1, .3, .6, .4])
    assert threshold(y, s) == .3
    r = metrics(y, s, .4)
    assert r["Precision"] == r["Recall"] == .5
    assert r["AP"] == pytest.approx((1 + 2/3)/2)


def test_holdout_labels_cannot_affect_fit():
    from fabsignal.core import analyze, ROOT
    x, m = load()
    test = partitions(m.time)[2]
    result, scores, weights = analyze(x, m)
    expected = pd.read_csv(ROOT / "reports/metrics.csv", index_col=0)
    np.testing.assert_allclose(result.loc[expected.index].values, expected.values, atol=1e-8)
    m.loc[test, "fail"] = 1 - m.loc[test, "fail"]
    changed, new_scores, new_weights = analyze(x, m)
    np.testing.assert_allclose(result.Cutoff, changed.Cutoff)
    np.testing.assert_allclose(scores, new_scores)
    np.testing.assert_allclose(weights, new_weights)
