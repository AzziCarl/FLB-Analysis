from pathlib import Path
import pandas as pd


PROCESSED_DIR = Path("data/processed")

PLAYER_FILE = PROCESSED_DIR / "player_season_stats_2025_2026.csv"
TEAM_FILE = PROCESSED_DIR / "team_season_stats_2025_2026.csv"


def main():
    players = pd.read_csv(PLAYER_FILE)
    teams = pd.read_csv(TEAM_FILE)

    print("\nTOP 10 SCORERS")
    print(players[["player", "team_name", "gp", "mpg", "ppg"]].sort_values("ppg", ascending=False).head(10))

    print("\nTOP 10 REBOUNDERS")
    print(players[["player", "team_name", "gp", "rpg"]].sort_values("rpg", ascending=False).head(10))

    print("\nTOP 10 ASSIST LEADERS")
    print(players[["player", "team_name", "gp", "apg"]].sort_values("apg", ascending=False).head(10))

    print("\nTEAM SCORING")
    print(teams[["team_name", "gp", "ppg", "rpg", "apg", "tov"]].sort_values("ppg", ascending=False))

    print("\nPLAYERS PER TEAM")
    print(players["team_name"].value_counts())

    print("\nMISSING TEAM NAMES")
    print(players[players["team_name"].isna()])


if __name__ == "__main__":
    main()