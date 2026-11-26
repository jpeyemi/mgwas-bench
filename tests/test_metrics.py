import numpy as np
import pandas as pd
import pytest

from bench import metrics as M

P = np.array([0.01, 0.04, 0.03, 0.2])


def test_adjust_bh_by_hand():
    # sorted 0.01, 0.03, 0.04, 0.2 -> p*n/rank = 0.04, 0.06, 0.0533, 0.2 -> running min from the top
    exp = np.array([0.04, 0.16 / 3, 0.16 / 3, 0.2])
    np.testing.assert_allclose(M.adjust(P, "bh"), exp)


def test_adjust_by_by_hand():
    c = 1 + 1 / 2 + 1 / 3 + 1 / 4
    exp = np.minimum(np.array([0.04, 0.16 / 3, 0.16 / 3, 0.2]) * c, 1)
    np.testing.assert_allclose(M.adjust(P, "by"), exp)


def test_adjust_caps_at_one_and_empty():
    np.testing.assert_allclose(M.adjust([0.9, 0.95, 1.0], "by"), [1, 1, 1])
    assert len(M.adjust([], "bh")) == 0


def test_average_precision_known():
    y, s = [1, 0, 1, 0], [4, 3, 2, 1]
    # precision at the two hits: 1 and 2/3, each worth recall 0.5
    assert M.average_precision(y, s) == pytest.approx(0.5 * 1 + 0.5 * 2 / 3)
    assert M.average_precision([1, 1, 0], [3, 2, 1]) == pytest.approx(1.0)
    assert np.isnan(M.average_precision([0, 0], [1, 2]))


def test_average_precision_ties_are_one_block():
    assert M.average_precision([1, 0], [1, 1]) == pytest.approx(0.5)
    assert M.average_precision([0, 1, 1], [1, 1, 0]) == pytest.approx(0.5 * 0.5 + 0.5 * 2 / 3)


def test_recall_at_precision_known():
    y, s = [1, 0, 1, 0], [4, 3, 2, 1]
    assert M.recall_at_precision(y, s, 0.95) == pytest.approx(0.5)
    assert M.recall_at_precision(y, s, 0.6) == pytest.approx(1.0)
    assert M.recall_at_precision([0, 1], [2, 1], 0.95) == 0.0


def _pairs():
    return pd.DataFrame({"pair_id": ["a|b", "c|d", "e|f"], "trait1": ["a", "c", "e"],
                         "trait2": ["b", "d", "f"], "truth": [1, -1, 0]})


def test_align_swapped_and_missing():
    res = pd.DataFrame({"variant": "v", "trait1": ["b", "c"], "trait2": ["a", "d"],
                        "pvalue": [0.001, 0.02], "direction": [1, -1]})
    m = M.align(_pairs(), res)
    assert list(m.pair_id) == ["a|b", "c|d", "e|f"]
    assert list(m.found) == [True, True, False]
    np.testing.assert_allclose(m.pvalue, [0.001, 0.02, 1.0])
    assert list(m.pred) == [1, -1, 0]


def test_align_keeps_smallest_duplicate():
    res = pd.DataFrame({"variant": "v", "trait1": ["a", "b"], "trait2": ["b", "a"],
                        "pvalue": [0.5, 0.01], "direction": [-1, 1]})
    m = M.align(_pairs(), res)
    assert m.pvalue.iloc[0] == pytest.approx(0.01) and m.pred.iloc[0] == 1


def test_score_sign_error_is_false_call():
    res = pd.DataFrame({"variant": "v", "trait1": ["a", "c"], "trait2": ["b", "d"],
                        "pvalue": [1e-6, 1e-6], "direction": [1, 1]})  # second has the wrong sign
    s = M.score(_pairs(), res)
    assert s["calls_BH@0.05"] == 2 and s["false_calls_BH@0.05"] == 1
    assert s["recall_BH@0.05"] == pytest.approx(0.5)
    assert s["coverage"] == pytest.approx(2 / 3)
