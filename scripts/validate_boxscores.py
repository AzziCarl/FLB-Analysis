from pathlib import Path
import pandas as pd


FILE = Path("data/processed/player_game_boxscores_2025_2026.csv")


def main():
    df = pd.read_csv(FILE)

    print("\nSHAPE")
    print(df.shape)

    print("\nCOLUMNS")
    print(list(df.columns))

    print("\nFIRST 20 ROWS")
    print(df.head(20))

    print("\nMISSING VALUES")
    print(df.isna().sum())

    print("\nGAMES FOUND")
    print(df["game_id"].nunique())

    print("\nTEAMS FOUND")
    print(df["team_from_url"].dropna().nunique())
    print(df["team_from_url"].dropna().unique())

    print("\nPLAYERS FOUND")
    print(df["player"].dropna().nunique())

    if "points" in df.columns:
        print("\nTOP SINGLE-GAME SCORING PERFORMANCES")
        print(
            df[["game_date", "team_from_url", "player", "points", "source"]]
            .sort_values("points", ascending=False)
            .head(20)
        )

    if "minutes" in df.columns:
        print("\nMINUTES SAMPLE")
        print(df[["player", "minutes"]].head(20))

    print("\nDUPLICATE PLAYER-GAME ROWS")
    possible_key = ["game_id", "team_from_url", "player"]
    existing_key = [col for col in possible_key if col in df.columns]
    print(df.duplicated(subset=existing_key).sum())


if __name__ == "__main__":
    main()