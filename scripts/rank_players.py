from pathlib import Path
import pandas as pd

from utils import normalize_series


PROCESSED_DIR = Path("data/processed")

PLAYER_FILE = PROCESSED_DIR / "player_season_stats_2025_2026.csv"
OUTPUT_FILE = PROCESSED_DIR / "player_rankings_2025_2026.csv"


def main():
    players = pd.read_csv(PLAYER_FILE)

    # Keep only players with enough games/minutes so rankings are not dominated by tiny samples
    players = players[
        (players["gp"] >= 3) &
        (players["mpg"] >= 10)
    ].copy()

    players["scoring_score"] = normalize_series(players["ppg"])
    players["rebounding_score"] = normalize_series(players["rpg"])
    players["playmaking_score"] = normalize_series(players["apg"])
    players["defense_score"] = normalize_series(players["spg"] + players["bpg"])
    players["efficiency_score"] = normalize_series(
        players["fg_pct"] + players["three_p_pct"] + players["ft_pct"]
    )

    players["turnover_penalty"] = normalize_series(players["tov"])

    players["player_score"] = (
        players["scoring_score"] * 0.35
        + players["rebounding_score"] * 0.15
        + players["playmaking_score"] * 0.20
        + players["defense_score"] * 0.15
        + players["efficiency_score"] * 0.15
        - players["turnover_penalty"] * 0.10
    )

    players["player_score"] = players["player_score"].round(3)

    rankings = players.sort_values(
        by=["player_score", "ppg", "apg", "rpg"],
        ascending=[False, False, False, False]
    ).reset_index(drop=True)

    rankings.insert(0, "player_rank", rankings.index + 1)

    rankings = rankings[
        [
            "player_rank",
            "player",
            "team_name",
            "team_abbreviation",
            "player_score",
            "gp",
            "mpg",
            "ppg",
            "rpg",
            "apg",
            "spg",
            "bpg",
            "tov",
            "fg_pct",
            "three_p_pct",
            "ft_pct",
        ]
    ]

    rankings.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nPLAYER RANKINGS")
    print(rankings.head(25))

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()