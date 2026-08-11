"""
Tests which team-level stats actually correlate with winning in THIS league,
this season - the missing piece that makes this project genuinely Moneyball-
flavored rather than just "rank stats and call it value."

Classic Moneyball wasn't "look past batting average" by itself - it was
PROVING (via regression) that on-base percentage predicted wins better than
the stats teams were paying for. This script is that same move: instead of
assuming a team "needs" whatever stat is below league average (which is what
build_team_needs() in build_team_style_profiles.py currently does), it checks
whether that stat actually correlates with win_percentage in real results.

IMPORTANT STATISTICAL CAVEAT - READ BEFORE TRUSTING THESE NUMBERS:
This league has 12 teams. A correlation across only 12 data points is very
noisy - a single unusual team (one injury-riddled roster, one early-season
anomaly) can swing a correlation coefficient substantially. Do not treat any
single-season, 12-team correlation as proven fact. Treat it as a hypothesis
worth re-checking once more seasons of data exist. p-values are reported for
transparency, but with n=12, even a "significant" p-value should be read with
real caution - it takes a very strong, consistent relationship to be
meaningful at this sample size.
"""

from pathlib import Path
import pandas as pd
from scipy.stats import pearsonr, spearmanr


PROCESSED_DIR = Path("data/processed")
REPORT_DIR = Path("reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

STRENGTHS_FILE = PROCESSED_DIR / "team_strengths_2025_2026.csv"
STYLE_FILE = PROCESSED_DIR / "team_style_profiles_2025_2026.csv"

OUTPUT_FILE = PROCESSED_DIR / "win_correlation_analysis_2025_2026.csv"

# Metrics that are MECHANICALLY/DEFINITIONALLY tied to win_percentage rather
# than being independent, testable hypotheses. E.g. net_score is just
# normalized point_difference_per_game, which is near-tautological with wins
# in basketball (you mostly win games by outscoring opponents - that's not a
# "finding"). These are excluded from the "genuine insight" ranking, though
# shown separately for completeness/sanity-checking.
TAUTOLOGICAL_METRICS = {
    "net_score",
    "win_score",
    "overall_strength_score",  # already includes win_score as an input (25% weight)
}

# Metrics where a HIGHER value is a bad thing (so we expect a negative
# correlation with winning, not a positive one) - flagged so the report
# reads correctly instead of looking like "this stat doesn't matter."
INVERTED_METRICS = {
    "turnover_problem_score",
    "foul_score",
}


def interpret_strength(abs_r):
    if abs_r >= 0.7:
        return "Strong"
    elif abs_r >= 0.5:
        return "Moderate"
    elif abs_r >= 0.3:
        return "Weak"
    else:
        return "Negligible"


def main():
    strengths = pd.read_csv(STRENGTHS_FILE)
    style = pd.read_csv(STYLE_FILE)

    # NOTE: build_team_style_profiles.py already merges most of team_strengths'
    # columns into team_style_profiles (offense_score, defense_score,
    # shooting_score, rebounding_score, turnover_control_score,
    # defensive_activity_score, overall_strength_score all already exist in
    # `style`). Re-merging the full strengths file would silently create
    # duplicate _x/_y columns for all of those - which is exactly what
    # happened on the first version of this script and quietly dropped 7
    # metrics from testing with no error. Only merge in what's genuinely new.
    only_in_strengths = set(strengths.columns) - set(style.columns)
    strengths_new_cols = ["team_name"] + sorted(only_in_strengths - {
        "wins", "losses", "win_percentage", "points_for_per_game",
        "points_against_per_game", "point_difference_per_game", "strength_rank",
        "overall_league_tier", "offense_league_tier", "defense_league_tier",
    })

    df = style.merge(strengths[strengths_new_cols], on="team_name", how="left")

    assert not any(col.endswith(("_x", "_y")) for col in df.columns), (
        "Merge produced duplicate suffixed columns - a metric would be silently "
        "dropped from testing. Check for column overlap between the two source files."
    )

    candidate_metrics = [
        "offense_score",
        "defense_score",
        "net_score",
        "win_score",
        "shooting_score",
        "ball_movement_score",
        "rebounding_score",
        "turnover_control_score",
        "defensive_activity_score",
        "overall_strength_score",
        "pace_score",
        "three_point_rate_score",
        "free_throw_rate_score",
        "assist_rate_score",
        "turnover_problem_score",
        "steal_score",
        "block_score",
        "foul_score",
    ]

    candidate_metrics = [m for m in candidate_metrics if m in df.columns]

    n_teams = len(df)

    rows = []
    for metric in candidate_metrics:
        x = df[metric]
        y = df["win_percentage"]

        pearson_r, pearson_p = pearsonr(x, y)
        spearman_r, spearman_p = spearmanr(x, y)

        rows.append({
            "metric": metric,
            "is_tautological": metric in TAUTOLOGICAL_METRICS,
            "expected_direction": "negative (higher = worse)" if metric in INVERTED_METRICS else "positive (higher = better)",
            "pearson_r": round(pearson_r, 3),
            "pearson_p_value": round(pearson_p, 3),
            "spearman_r": round(spearman_r, 3),
            "spearman_p_value": round(spearman_p, 3),
            "strength": interpret_strength(abs(pearson_r)),
            "n_teams": n_teams,
        })

    result = pd.DataFrame(rows)

    # Rank genuine (non-tautological) findings by strength of relationship
    genuine = result[~result["is_tautological"]].copy()
    genuine["abs_pearson_r"] = genuine["pearson_r"].abs()
    genuine = genuine.sort_values("abs_pearson_r", ascending=False).drop(columns="abs_pearson_r")

    tautological = result[result["is_tautological"]].copy()

    final = pd.concat([genuine, tautological], ignore_index=True)
    final.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\n" + "=" * 80)
    print(f"WIN-CORRELATION ANALYSIS ({n_teams} teams, {n_teams-2} degrees of freedom)")
    print("=" * 80)
    print(
        "CAVEAT: n=12 teams means correlations here are noisy. Read 'Strong'/"
        "'Moderate' as 'worth re-checking next season', not proven fact.\n"
    )

    print("--- GENUINE, TESTABLE RELATIONSHIPS (excludes tautological metrics) ---")
    print(
        genuine[["metric", "pearson_r", "pearson_p_value", "strength", "expected_direction"]]
        .to_string(index=False)
    )

    print("\n--- TAUTOLOGICAL METRICS (shown for completeness, not real findings) ---")
    print(
        tautological[["metric", "pearson_r", "pearson_p_value"]]
        .to_string(index=False)
    )

    # Flag anything currently used as a "team need" trigger whose real-world
    # correlation with winning turns out to be weak/negligible - this is the
    # direct, actionable payoff: which of build_team_needs()'s assumptions
    # actually hold up against real results in this league.
    need_related_metrics = {
        "offense_score": "scoring",
        "defense_score": "defense",
        "shooting_score": "shooting",
        "assist_rate_score": "playmaking",
        "rebounding_score": "rebounding",
        "turnover_problem_score": "ball security",
        "foul_score": "discipline",
        "three_point_rate_score": "spacing",
        "free_throw_rate_score": "rim pressure",
    }

    print("\n--- HOW THIS LINES UP WITH build_team_needs() ASSUMPTIONS ---")
    for metric, need_label in need_related_metrics.items():
        match = genuine[genuine["metric"] == metric]
        if match.empty:
            continue
        r = match.iloc[0]["pearson_r"]
        strength = match.iloc[0]["strength"]
        print(f"  '{need_label}' (via {metric}): r={r}, {strength} relationship with winning")

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()
