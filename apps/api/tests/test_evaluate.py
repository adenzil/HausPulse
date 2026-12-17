from scripts.evaluate import accepted, calibrate


def row(expected, scores, category="hot_water", mode="atlas"):
    return dict(expected=expected, scores=scores, topCategory=category, mode=mode)


def test_calibrate_prefers_correct_coverage_and_abstains_on_ties():
    preferred = row("hot_water", [0.85, 0.6])
    lower_score = row("hot_water", [0.8, 0.6])
    misranked = row("lift", [0.9, 0.75])
    wrong_building = row(None, [0.79])
    ambiguous = row("hot_water", [0.95, 0.95])
    fallback = row("hot_water", [], mode="rules")
    cases = [preferred, lower_score, misranked, wrong_building, ambiguous, fallback]
    thresholds = calibrate(cases)
    assert [accepted(case, thresholds) for case in cases] == [
        "hot_water",
        "hot_water",
        None,
        None,
        None,
        None,
    ]


def test_calibrate_disables_preference_when_no_safe_threshold():
    cases = [row("hot_water", [0.8, 0.6]), row(None, [0.9, 0.5])]
    assert calibrate(cases) is None


def test_single_candidate_development_learns_no_extra_margin():
    thresholds = calibrate([row("hot_water", [0.8]), row(None, [0.7, 0.7])])
    assert accepted(row("hot_water", [0.9, 0.7]), thresholds) == "hot_water"
    assert accepted(row("hot_water", [0.9, 0.9]), thresholds) is None
