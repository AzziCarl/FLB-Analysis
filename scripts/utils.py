"""
Shared utilities for the FLB analysis pipeline.

This module exists so that normalize_series() and label_league_tier() have
ONE definition, used by every build_*.py / rank_*.py script that needs them.
Previously these were copy-pasted identically into 6 different files -
functional at the time, but a change to one copy (e.g. how NaN is handled)
would silently NOT propagate to the others, and nothing would warn you.
"""


def normalize_series(series):
    """
    Min-max scales values to 0-1 RELATIVE TO THIS SEASON'S FIELD ONLY.
    A score of 1.0 means 'best in this dataset', not 'objectively elite'.
    Do not compare these scores across different seasons.
    """
    minimum = series.min()
    maximum = series.max()

    if maximum == minimum:
        return series * 0

    return (series - minimum) / (maximum - minimum)


def label_league_tier(value):
    """
    Labels a team's standing relative to the rest of THIS SEASON's league only.
    'Elite' means top of this season's field, not an absolute/historical benchmark.
    These tiers are not comparable across different seasons until multiple
    seasons of data exist to anchor the thresholds in real historical context.
    """
    if value >= 0.75:
        return "Elite (this season)"
    elif value >= 0.55:
        return "Good (this season)"
    elif value >= 0.40:
        return "Average (this season)"
    else:
        return "Weak (this season)"
