import numpy as np
import pandas as pd

from bench.report import recall_by_strength


def test_recall_by_strength_paper_tiers_one_size_per_dataset():
    assoc = pd.DataFrame({"effect_size": [0.5, 0.5, 2.0], "recall_BH@0.05": [0.2, 0.4, 0.9]})
    out = recall_by_strength(assoc)
    assert set(out) == {"recall_at[0.5]", "recall_at[2]"}
    assert np.allclose([out["recall_at[0.5]"], out["recall_at[2]"]], [0.3, 0.9])


def test_recall_by_strength_panx_averages_both_signs():
    assoc = pd.DataFrame({"effect_size": [1.0, 1.0], "recall_BH@0.05": [0.5, 0.5],
                          "recall_BH@0.05[I=+0.25]": [0.1, 0.3], "recall_BH@0.05[I=-0.25]": [0.0, 0.2],
                          "recall_BH@0.05[I=+1]": [0.8, 1.0], "recall_BH@0.05[I=-1]": [0.6, 0.6]})
    out = recall_by_strength(assoc)
    assert set(out) == {"recall_at[0.25]", "recall_at[1]"}
    assert np.isclose(out["recall_at[0.25]"], 0.15) and np.isclose(out["recall_at[1]"], 0.75)


def test_recall_by_strength_empty():
    assert recall_by_strength(pd.DataFrame(columns=["effect_size", "recall_BH@0.05"])) == {}
