from pathlib import Path
import pandas as pd


GAME_FILE = Path("data/processed/game_results_2025_2026.csv")
OUTPUT_FILE = Path("data/processed/standings_2025_2026.csv")


def main():
    games = pd.read_csv(GAME_FILE)

    teams = sorted(set(games["home_team"]).union(set(games["away_team"])))

    rows = []

    for team in teams:
        home_games = games[games["home_team"] == team]
        away_games = games[games["away_team"] == team]

        games_played = len(home_games) + len(away_games)

        home_wins = len(home_games[home_games["winner"] == team])
        away_wins = len(away_games[away_games["winner"] == team])

        home_losses = len(home_games) - home_wins
        away_losses = len(away_games) - away_wins

        wins = home_wins + away_wins
        losses = home_losses + away_losses

        points_for = home_games["home_score"].sum() + away_games["away_score"].sum()
        points_against = home_games["away_score"].sum() + away_games["home_score"].sum()

        point_difference = points_for - points_against

        win_percentage = wins / games_played if games_played > 0 else 0

        rows.append(
            {
                "team": team,
                "games_played": games_played,
                "wins": wins,
                "losses": losses,
                "win_percentage": round(win_percentage, 3),
                "points_for": int(points_for),
                "points_against": int(points_against),
                "point_difference": int(point_difference),
                "points_for_per_game": round(points_for / games_played, 2),
                "points_against_per_game": round(points_against / games_played, 2),
                "point_difference_per_game": round(point_difference / games_played, 2),
                "home_wins": home_wins,
                "home_losses": home_losses,
                "away_wins": away_wins,
                "away_losses": away_losses,
            }
        )

    standings = pd.DataFrame(rows)

    standings = standings.sort_values(
        by=["wins", "point_difference", "points_for"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    standings.insert(0, "rank", standings.index + 1)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    standings.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nSTANDINGS")
    print(standings)

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()