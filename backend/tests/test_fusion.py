import pytest

from app.retrieval.fusion import reciprocal_rank_fusion


def test_scores_follow_rrf_formula():
    fused = dict(reciprocal_rank_fusion([["a", "b"], ["b", "c"]], rrf_k=60))
    assert fused["a"] == pytest.approx(1 / 61)
    assert fused["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert fused["c"] == pytest.approx(1 / 62)


def test_items_in_both_rankings_rank_first():
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["d", "e", "c"]])
    assert fused[0][0] == "c"
    assert [item for item, _ in fused[1:3]] == ["a", "d"]


def test_results_are_sorted_and_unique():
    fused = reciprocal_rank_fusion([["x", "y", "z"], ["z", "y", "x"], ["y"]])
    ids = [item for item, _ in fused]
    scores = [score for _, score in fused]
    assert len(ids) == len(set(ids)) == 3
    assert scores == sorted(scores, reverse=True)
    assert ids[0] == "y"


def test_empty_rankings():
    assert reciprocal_rank_fusion([]) == []
    assert reciprocal_rank_fusion([[], ["a"]]) == [("a", pytest.approx(1 / 61))]
