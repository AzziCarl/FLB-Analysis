from pathlib import Path
import pandas as pd

from utils import normalize_series


PROCESSED_DIR = Path("data/processed")

TEAM_PROFILES_FILE = PROCESSED_DIR / "team_profiles_2025_2026.csv"
OUTPUT_FILE = PROCESSED_DIR / "team_power_rankings_2025_2026.csv"


def main():
    teams = pd.read_csv(TEAM_PROFILES_FILE)

    teams["win_score"] = normalize_series(teams["win_percentage"])
    teams["point_diff_score"] = normalize_series(teams["point_difference_per_game"])
    teams["offense_score"] = normalize_series(teams["points_for_per_game"])
    teams["defense_score"] = 1 - normalize_series(teams["points_against_per_game"])

    teams["power_score"] = (
        teams["win_score"] * 0.40
        + teams["point_diff_score"] * 0.30
        + teams["offense_score"] * 0.15
        + teams["defense_score"] * 0.15
    )

    teams["power_score"] = teams["power_score"].round(3)

    rankings = teams.sort_values(
        by=["power_score", "wins", "point_difference"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    rankings.insert(0, "power_rank", rankings.index + 1)

    rankings = rankings[
        [
            "power_rank",
            "team_name",
            "power_score",
            "wins",
            "losses",
            "win_percentage",
            "points_for_per_game",
            "points_against_per_game",
            "point_difference_per_game",
            "home_wins",
            "home_losses",
            "away_wins",
            "away_losses",
        ]
    ]

    rankings.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nTEAM POWER RANKINGS")
    print(rankings)

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()