from pathlib import Path
import pandas as pd

from utils import normalize_series


PROCESSED_DIR = Path("data/processed")

PLAYER_FILE = PROCESSED_DIR / "player_season_stats_2025_2026.csv"
OUTPUT_FILE = PROCESSED_DIR / "player_efficiency_rankings_2025_2026.csv"


def main():
    players = pd.read_csv(PLAYER_FILE)

    players = players[
        (players["gp"] >= 3) &
        (players["mpg"] >= 10)
    ].copy()

    players["simple_production"] = (
        players["ppg"]
        + players["rpg"]
        + players["apg"]
        + players["spg"]
        + players["bpg"]
        - players["tov"]
    )

    players["production_per_minute"] = players["simple_production"] / players["mpg"]

    players["assist_turnover_ratio"] = players["apg"] / players["tov"].replace(0, 0.1)

    players["shooting_score_raw"] = (
        players["fg_pct"] * 0.40
        + players["three_p_pct"] * 0.35
        + players["ft_pct"] * 0.25
    )

    players["production_score"] = normalize_series(players["production_per_minute"])
    players["shooting_score"] = normalize_series(players["shooting_score_raw"])
    players["passing_security_score"] = normalize_series(players["assist_turnover_ratio"])
    players["defensive_activity_score"] = normalize_series(players["spg"] + players["bpg"])

    players["efficiency_score"] = (
        players["production_score"] * 0.35
        + players["shooting_score"] * 0.30
        + players["passing_security_score"] * 0.20
        + players["defensive_activity_score"] * 0.15
    )

    players["efficiency_score"] = players["efficiency_score"].round(3)
    players["production_per_minute"] = players["production_per_minute"].round(3)
    players["assist_turnover_ratio"] = players["assist_turnover_ratio"].round(2)

    rankings = players.sort_values(
        by=["efficiency_score", "production_per_minute", "shooting_score_raw"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    rankings.insert(0, "efficiency_rank", rankings.index + 1)

    rankings = rankings[
        [
            "efficiency_rank",
            "player",
            "team_name",
            "team_abbreviation",
            "efficiency_score",
            "gp",
            "mpg",
            "ppg",
            "rpg",
            "apg",
            "spg",
            "bpg",
            "tov",
            "production_per_minute",
            "assist_turnover_ratio",
            "fg_pct",
            "three_p_pct",
            "ft_pct",
        ]
    ]

    rankings.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nPLAYER EFFICIENCY RANKINGS")
    print(rankings.head(25))

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()