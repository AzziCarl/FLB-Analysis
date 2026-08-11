from pathlib import Path
import pandas as pd


DATA_DIR = Path("data/raw/realgm")

PLAYER_FILE = DATA_DIR / "realgm_lebanon_player_stats_2025_2026.csv"
TEAM_FILE = DATA_DIR / "realgm_lebanon_team_stats_2025_2026.csv"


def inspect_file(path, name):
    print("\n" + "=" * 80)
    print(name)
    print("=" * 80)

    df = pd.read_csv(path)

    print("\nShape:")
    print(df.shape)

    print("\nColumns:")
    print(list(df.columns))

    print("\nFirst 5 rows:")
    print(df.head())

    print("\nMissing values:")
    print(df.isna().sum())

    print("\nDuplicates:")
    print(df.duplicated().sum())

    return df


def main():
    player_df = inspect_file(PLAYER_FILE, "PLAYER STATS")
    team_df = inspect_file(TEAM_FILE, "TEAM STATS")

    print("\n" + "=" * 80)
    print("PLAYER TEAMS FOUND")
    print("=" * 80)

    possible_team_cols = ["team", "teams", "tm"]

    for col in possible_team_cols:
        if col in player_df.columns:
            print(player_df[col].dropna().unique())
            break

    print("\n" + "=" * 80)
    print("TEAM NAMES FOUND")
    print("=" * 80)

    possible_name_cols = ["team", "name", "club"]

    for col in possible_name_cols:
        if col in team_df.columns:
            print(team_df[col].dropna().unique())
            break


if __name__ == "__main__":
    main()