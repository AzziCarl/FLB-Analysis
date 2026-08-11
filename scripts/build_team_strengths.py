from pathlib import Path
import pandas as pd

from utils import normalize_series, label_league_tier


PROCESSED_DIR = Path("data/processed")

TEAM_PROFILES_FILE = PROCESSED_DIR / "team_profiles_2025_2026.csv"
OUTPUT_FILE = PROCESSED_DIR / "team_strengths_2025_2026.csv"


def main():
    teams = pd.read_csv(TEAM_PROFILES_FILE)

    teams["offense_score"] = normalize_series(teams["points_for_per_game"])
    teams["defense_score"] = 1 - normalize_series(teams["points_against_per_game"])
    teams["net_score"] = normalize_series(teams["point_difference_per_game"])
    teams["win_score"] = normalize_series(teams["win_percentage"])

    teams["shooting_score"] = normalize_series(
        teams["realgm_fg_pct"] * 0.45
        + teams["realgm_three_p_pct"] * 0.35
        + teams["realgm_ft_pct"] * 0.20
    )

    teams["ball_movement_score"] = normalize_series(teams["realgm_apg"])
    teams["rebounding_score"] = normalize_series(teams["realgm_rpg"])
    teams["turnover_control_score"] = 1 - normalize_series(teams["realgm_tov"])
    teams["defensive_activity_score"] = normalize_series(
        teams["realgm_spg"] + teams["realgm_bpg"]
    )

    teams["overall_strength_score"] = (
        teams["win_score"] * 0.25
        + teams["net_score"] * 0.25
        + teams["offense_score"] * 0.15
        + teams["defense_score"] * 0.15
        + teams["shooting_score"] * 0.10
        + teams["turnover_control_score"] * 0.10
    )

    score_cols = [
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
    ]

    for col in score_cols:
        teams[col] = teams[col].round(3)

    teams["offense_league_tier"] = teams["offense_score"].apply(label_league_tier)
    teams["defense_league_tier"] = teams["defense_score"].apply(label_league_tier)
    teams["overall_league_tier"] = teams["overall_strength_score"].apply(label_league_tier)

    strengths = teams.sort_values(
        by=["overall_strength_score", "wins", "point_difference_per_game"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    strengths.insert(0, "strength_rank", strengths.index + 1)

    strengths = strengths[
        [
            "strength_rank",
            "team_name",
            "overall_strength_score",
            "overall_league_tier",
            "offense_score",
            "offense_league_tier",
            "defense_score",
            "defense_league_tier",
            "net_score",
            "win_score",
            "shooting_score",
            "ball_movement_score",
            "rebounding_score",
            "turnover_control_score",
            "defensive_activity_score",
            "wins",
            "losses",
            "win_percentage",
            "points_for_per_game",
            "points_against_per_game",
            "point_difference_per_game",
        ]
    ]

    strengths.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nTEAM STRENGTHS")
    print(strengths)

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()