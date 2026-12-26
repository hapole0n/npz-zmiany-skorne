"""Rankings: equal to the published ones where those were right."""

import numpy as np
import pytest

from skintex import selection, tables


@pytest.mark.parametrize("method", ["FISHER", "ANOVA", "RFE", "SFS"])
def test_published_rankings(training, method):
    names, z, y = training
    order = [names[i] for i in selection.rank(method, z, y)]
    assert order == tables.published_ranking(method, corrected=method == "FISHER")


def test_backward_selection_ends_as_published(training):
    """The last seven removals, enough to see the first eight places of the ranking."""
    names, z, y = training
    published = tables.published_ranking("SBS")
    columns = sorted(names.index(n) for n in published[:8])
    order, scores = selection.backward_ranking(z[:, columns], y, selection.resubstitution_score())
    assert [names[columns[i]] for i in order] == published[:8]
    assert scores[0] == pytest.approx(0.4932, abs=5e-5)  # curve in the report of lab 4


def test_script_sorted_ranks_instead_of_scores():
    """The Fisher order used in November has little to do with the Fisher scores."""
    used, right = tables.published_ranking("FISHER"), tables.published_ranking("FISHER", corrected=True)
    assert np.corrcoef([right.index(n) for n in used], range(22))[0, 1] < 0.3


def test_relieff_of_the_library_divides_by_the_prior(training):
    names, z, y = training
    published = tables.published_ranking("RELIEF", corrected=True)
    library = np.argsort(-selection.relieff(z, y, divide_by_prior=True), kind="stable")
    paper = np.argsort(-selection.relieff(z, y), kind="stable")
    assert [names[i] for i in library] == published
    assert [names[i] for i in paper] != published


def test_relieff_finds_the_informative_column():
    rng = np.random.default_rng(3)
    y = np.repeat([0, 1, 2], 60)
    x = rng.normal(size=(180, 5))
    x[:, 2] += 4 * y
    w = selection.relieff(x, y)
    assert w.argmax() == 2 and w[2] > 0


def test_resubstitution_is_optimistic():
    """On pure noise a 5-NN scored on its own training rows looks far better than chance."""
    rng = np.random.default_rng(0)
    x, y = rng.normal(size=(300, 3)), rng.integers(0, 5, 300)
    assert selection.resubstitution_score()(x, y) > 0.35
    assert selection.cross_validated_score()(x, y) < 0.28


def test_selector_works_inside_a_pipeline(training):
    _, z, y = training
    s = selection.RankingSelector("anova", 5).fit(z, y)
    assert s.transform(z).shape[1] == 5
    assert set(np.flatnonzero(s.get_support())) == set(s.ranking_[:5])
    with pytest.raises(ValueError, match="unknown method"):
        selection.rank("magic", z, y)
