from pathlib import Path
import pandas as pd


GAME_FILE = Path("data/processed/game_results_2025_2026.csv")


def main():
    games = pd.read_csv(GAME_FILE)

    print("\nSHAPE")
    print(games.shape)

    print("\nCOLUMNS")
    print(list(games.columns))

    print("\nFIRST 10 GAMES")
    print(games.head(10))

    print("\nMISSING VALUES")
    print(games.isna().sum())

    print("\nFINISHED GAMES ONLY")
    finished = games.dropna(subset=["home_score", "away_score"])
    print(finished.shape)

    print("\nTOP TEAMS BY WINS")
    wins = finished["winner"].value_counts()
    print(wins)

    print("\nAVG POINT DIFFERENCE BY HOME TEAM")
    print(
        finished.groupby("home_team")["point_difference"]
        .mean()
        .sort_values(ascending=False)
    )

    print("\nHOME WINS")
    home_wins = finished[finished["winner"] == finished["home_team"]]
    print(len(home_wins))

    print("\nAWAY WINS")
    away_wins = finished[finished["winner"] == finished["away_team"]]
    print(len(away_wins))

    print("\nPOSSIBLE DUPLICATES")
    print(games.duplicated(subset=["date", "home_team", "away_team"]).sum())

    print("\nWINNER-CONSISTENCY CHECK")
    print(
        "scrape_realgm_games.py infers home_score/away_score from a W/L label "
        "rather than reading them directly off the page (see "
        "parse_home_away_and_scores()). This independently re-derives the "
        "winner from the scores alone and checks it matches the recorded "
        "'winner' field, to catch any case where that inference logic was wrong."
    )

    expected_winner = pd.Series(pd.NA, index=finished.index, dtype="object")
    expected_winner[finished["home_score"] > finished["away_score"]] = finished["home_team"]
    expected_winner[finished["away_score"] > finished["home_score"]] = finished["away_team"]

    tied_games = finished[finished["home_score"] == finished["away_score"]]
    print(f"Games with home_score == away_score (should be 0 - basketball has no ties): {len(tied_games)}")
    if not tied_games.empty:
        print(tied_games[["date", "home_team", "away_team", "home_score", "away_score"]])

    mismatches = finished[finished["winner"] != expected_winner]
    print(f"Games where 'winner' does NOT match the higher score: {len(mismatches)}")
    if not mismatches.empty:
        print(
            mismatches[
                ["date", "home_team", "away_team", "home_score", "away_score", "winner"]
            ]
        )

    expected_point_diff = finished["home_score"] - finished["away_score"]
    point_diff_mismatches = finished[finished["point_difference"] != expected_point_diff]
    print(f"Games where 'point_difference' != home_score - away_score: {len(point_diff_mismatches)}")
    if not point_diff_mismatches.empty:
        print(
            point_diff_mismatches[
                ["date", "home_team", "away_team", "home_score", "away_score", "point_difference"]
            ]
        )


if __name__ == "__main__":
    main()