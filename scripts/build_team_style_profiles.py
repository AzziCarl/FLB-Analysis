from pathlib import Path
import pandas as pd

from utils import normalize_series


PROCESSED_DIR = Path("data/processed")

TEAM_STATS_FILE = PROCESSED_DIR / "team_season_stats_2025_2026.csv"
STANDINGS_FILE = PROCESSED_DIR / "standings_2025_2026.csv"
TEAM_STRENGTHS_FILE = PROCESSED_DIR / "team_strengths_2025_2026.csv"
WIN_CORRELATION_FILE = PROCESSED_DIR / "win_correlation_analysis_2025_2026.csv"

OUTPUT_FILE = PROCESSED_DIR / "team_style_profiles_2025_2026.csv"

# Maps each "need" label to the underlying metric column tested in
# build_win_correlation_analysis.py, so a team's needs can be weighted by how
# strongly that stat actually correlates with winning in this league -
# instead of every need being treated as equally important just because it's
# below league average.
NEED_TO_CORRELATION_METRIC = {
    "scoring": "offense_score",
    "defense": "defense_score",
    "shooting": "shooting_score",
    "playmaking": "assist_rate_score",
    "rebounding": "rebounding_score",
    "ball security": "turnover_problem_score",
    "discipline": "foul_score",
    "spacing": "three_point_rate_score",
    "rim pressure": "free_throw_rate_score",
}


def load_need_correlation_weights():
    """
    Loads |pearson_r| (strength of relationship with win_percentage) for each
    need, from win_correlation_analysis_2025_2026.csv. Falls back to equal
    weighting (1.0 for everything - the previous behavior) if that file
    doesn't exist yet, so this doesn't hard-break for anyone who hasn't run
    build_win_correlation_analysis.py.

    NOTE: that analysis is based on n=12 teams (one season) - a real but
    noisy signal, not proven fact. See build_win_correlation_analysis.py for
    the full caveat. Re-run it each season and these weights will update
    automatically the next time this script runs.
    """
    if not WIN_CORRELATION_FILE.exists():
        print(
            "NOTE: win_correlation_analysis_2025_2026.csv not found - "
            "team needs will use equal weighting. Run "
            "build_win_correlation_analysis.py first for evidence-weighted needs."
        )
        return {}

    corr = pd.read_csv(WIN_CORRELATION_FILE)
    metric_to_abs_r = dict(zip(corr["metric"], corr["pearson_r"].abs()))

    return {
        need: metric_to_abs_r[metric]
        for need, metric in NEED_TO_CORRELATION_METRIC.items()
        if metric in metric_to_abs_r
    }


NEED_CORRELATION_WEIGHTS = load_need_correlation_weights()


def label_high_medium_low(value):
    if value >= 0.67:
        return "High"
    elif value >= 0.34:
        return "Medium"
    else:
        return "Low"


def label_pace(value):
    if value >= 0.67:
        return "Fast Pace"
    elif value >= 0.34:
        return "Medium Pace"
    else:
        return "Slow Pace"


def label_shot_profile(row):
    three = row["three_point_rate_score"]
    ft = row["free_throw_rate_score"]

    if three >= 0.67 and ft < 0.50:
        return "Three-Point Heavy"
    elif ft >= 0.67 and three < 0.50:
        return "Rim Pressure / Free Throw Heavy"
    elif three >= 0.55 and ft >= 0.55:
        return "Aggressive Inside-Out Offense"
    elif three < 0.34 and ft < 0.34:
        return "Low-Spacings / Low-Rim Pressure"
    else:
        return "Balanced Shot Profile"


def label_ball_movement(value):
    if value >= 0.67:
        return "Ball-Movement Offense"
    elif value >= 0.34:
        return "Balanced Creation"
    else:
        return "Individual-Creation Heavy"


def label_defensive_identity(row):
    steals = row["steal_score"]
    blocks = row["block_score"]
    defense = row["defense_score"]
    fouls = row["foul_score"]

    if defense >= 0.60 and steals >= 0.60:
        return "Pressure Defensive Team"
    elif defense >= 0.60 and blocks >= 0.60:
        return "Rim Protection Defensive Team"
    elif defense >= 0.60:
        return "Solid Defensive Team"
    elif fouls >= 0.67:
        return "Foul-Heavy / Undisciplined Defense"
    else:
        return "Weak Defensive Team"


def label_system_type(row):
    pace = row["pace_score"]
    offense = row["offense_score"]
    defense = row["defense_score"]
    three = row["three_point_rate_score"]
    assist = row["assist_rate_score"]
    rebound = row["rebounding_score"]

    if offense >= 0.65 and defense >= 0.65:
        return "Balanced Contender"
    elif pace >= 0.65 and offense >= 0.60:
        return "Fast Offensive Team"
    elif defense >= 0.65 and pace < 0.50:
        return "Slow Defensive Team"
    elif three >= 0.65:
        return "Perimeter-Oriented Team"
    elif assist >= 0.65:
        return "Ball-Movement System"
    elif rebound >= 0.65:
        return "Physical Rebounding Team"
    elif offense < 0.40 and defense < 0.40:
        return "Struggling Team"
    elif offense >= 0.60 and defense < 0.40:
        return "Offense-First Weak Defense Team"
    elif defense >= 0.60 and offense < 0.40:
        return "Defense-First Limited Offense Team"
    else:
        return "Balanced / Mixed Identity"


def build_team_needs(row):
    needs = []

    # Each candidate need: (label, team's actual score, threshold, direction).
    # direction="below" means a LOWER score than threshold is a deficiency;
    # direction="above" means a HIGHER score than threshold is a deficiency
    # (e.g. turnover_problem_score and foul_score - higher is worse).
    candidates = [
        ("scoring", row["offense_score"], 0.40, "below"),
        ("defense", row["defense_score"], 0.40, "below"),
        ("shooting", row["shooting_score"], 0.40, "below"),
        ("playmaking", row["assist_rate_score"], 0.40, "below"),
        ("rebounding", row["rebounding_score"], 0.40, "below"),
        ("ball security", row["turnover_problem_score"], 0.60, "above"),
        ("discipline", row["foul_score"], 0.60, "above"),
        ("spacing", row["three_point_rate_score"], 0.35, "below"),
        ("rim pressure", row["free_throw_rate_score"], 0.35, "below"),
    ]

    weighted = []
    for label, score, threshold, direction in candidates:
        if direction == "below":
            deficiency = threshold - score
        else:
            deficiency = score - threshold

        if deficiency <= 0:
            continue  # not actually a deficiency for this team

        # Weight by how strongly this stat has been shown to correlate with
        # actual winning in this league (see build_win_correlation_analysis.py
        # / win_correlation_analysis_2025_2026.csv). Falls back to 1.0 (equal
        # weighting - the old behavior) if that analysis hasn't been run yet,
        # so this doesn't hard-break for anyone who skips that step.
        weight = NEED_CORRELATION_WEIGHTS.get(label, 1.0)
        weighted.append((label, deficiency * weight))

    # Rank by weighted severity (most pressing, evidence-backed need first),
    # not by the order checks happened to appear in code.
    weighted.sort(key=lambda x: x[1], reverse=True)
    needs = [label for label, _ in weighted]

    while len(needs) < 3:
        needs.append("depth")

    return needs[:3]


def main():
    team_stats = pd.read_csv(TEAM_STATS_FILE)
    standings = pd.read_csv(STANDINGS_FILE)
    strengths = pd.read_csv(TEAM_STRENGTHS_FILE)

    standings = standings.rename(columns={"team": "team_name"})

    df = team_stats.merge(
        standings[
            [
                "team_name",
                "wins",
                "losses",
                "win_percentage",
                "points_for_per_game",
                "points_against_per_game",
                "point_difference_per_game",
            ]
        ],
        on="team_name",
        how="left",
    )

    df = df.merge(
        strengths[
            [
                "team_name",
                "offense_score",
                "defense_score",
                "shooting_score",
                "rebounding_score",
                "turnover_control_score",
                "defensive_activity_score",
                "overall_strength_score",
            ]
        ],
        on="team_name",
        how="left",
    )

    # Estimated style metrics
    df["estimated_possessions"] = (
        df["fga"]
        + 0.44 * df["fta"]
        - df["orb"]
        + df["tov"]
    )

    df["three_point_rate"] = df["three_pa"] / df["fga"].replace(0, pd.NA)
    df["free_throw_rate"] = df["fta"] / df["fga"].replace(0, pd.NA)
    df["assist_rate_proxy"] = df["apg"] / df["fgm"].replace(0, pd.NA)
    df["turnover_rate_proxy"] = df["tov"] / df["estimated_possessions"].replace(0, pd.NA)

    df["steals_blocks"] = df["spg"] + df["bpg"]

    # Normalized style scores
    df["pace_score"] = normalize_series(df["estimated_possessions"])
    df["three_point_rate_score"] = normalize_series(df["three_point_rate"])
    df["free_throw_rate_score"] = normalize_series(df["free_throw_rate"])
    df["assist_rate_score"] = normalize_series(df["assist_rate_proxy"])
    df["turnover_problem_score"] = normalize_series(df["turnover_rate_proxy"])
    df["steal_score"] = normalize_series(df["spg"])
    df["block_score"] = normalize_series(df["bpg"])
    df["foul_score"] = normalize_series(df["pf"])

    # Labels
    df["pace_label"] = df["pace_score"].apply(label_pace)
    df["shot_profile_label"] = df.apply(label_shot_profile, axis=1)
    df["ball_movement_label"] = df["assist_rate_score"].apply(label_ball_movement)
    df["defensive_identity_label"] = df.apply(label_defensive_identity, axis=1)
    df["system_type"] = df.apply(label_system_type, axis=1)

    needs = df.apply(build_team_needs, axis=1)
    df["team_need_1"] = needs.apply(lambda x: x[0])
    df["team_need_2"] = needs.apply(lambda x: x[1])
    df["team_need_3"] = needs.apply(lambda x: x[2])

    round_cols = [
        "estimated_possessions",
        "three_point_rate",
        "free_throw_rate",
        "assist_rate_proxy",
        "turnover_rate_proxy",
        "pace_score",
        "three_point_rate_score",
        "free_throw_rate_score",
        "assist_rate_score",
        "turnover_problem_score",
        "steal_score",
        "block_score",
        "foul_score",
    ]

    for col in round_cols:
        df[col] = df[col].round(3)

    output = df[
        [
            "team_name",
            "wins",
            "losses",
            "win_percentage",
            "points_for_per_game",
            "points_against_per_game",
            "point_difference_per_game",

            "estimated_possessions",
            "pace_score",
            "pace_label",

            "three_point_rate",
            "three_point_rate_score",
            "free_throw_rate",
            "free_throw_rate_score",
            "shot_profile_label",

            "assist_rate_proxy",
            "assist_rate_score",
            "ball_movement_label",

            "turnover_rate_proxy",
            "turnover_problem_score",
            "turnover_control_score",

            "offense_score",
            "defense_score",
            "shooting_score",
            "rebounding_score",
            "defensive_activity_score",
            "overall_strength_score",
            "steal_score",
            "block_score",
            "foul_score",

            "defensive_identity_label",
            "system_type",

            "team_need_1",
            "team_need_2",
            "team_need_3",
        ]
    ].copy()

    output = output.sort_values(
        by=["overall_strength_score", "win_percentage", "point_difference_per_game"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    output.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nTEAM STYLE PROFILES")
    print(
        output[
            [
                "team_name",
                "pace_label",
                "shot_profile_label",
                "ball_movement_label",
                "defensive_identity_label",
                "system_type",
                "team_need_1",
                "team_need_2",
                "team_need_3",
            ]
        ]
    )

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()