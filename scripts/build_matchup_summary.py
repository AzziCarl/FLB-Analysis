from pathlib import Path
import pandas as pd


PROCESSED_DIR = Path("data/processed")

GAME_FILE = PROCESSED_DIR / "game_results_2025_2026.csv"
OUTPUT_FILE = PROCESSED_DIR / "matchup_summary_2025_2026.csv"


def main():
    games = pd.read_csv(GAME_FILE)

    rows = []

    teams = sorted(set(games["home_team"]).union(set(games["away_team"])))

    for team in teams:
        for opponent in teams:
            if team == opponent:
                continue

            home_games = games[
                (games["home_team"] == team) &
                (games["away_team"] == opponent)
            ]

            away_games = games[
                (games["away_team"] == team) &
                (games["home_team"] == opponent)
            ]

            matchup_games = pd.concat([home_games, away_games], ignore_index=True)

            if matchup_games.empty:
                continue

            games_played = len(matchup_games)

            wins = len(matchup_games[matchup_games["winner"] == team])
            losses = games_played - wins

            points_for = (
                home_games["home_score"].sum()
                + away_games["away_score"].sum()
            )

            points_against = (
                home_games["away_score"].sum()
                + away_games["home_score"].sum()
            )

            point_difference = points_for - points_against
            win_percentage = wins / games_played if games_played > 0 else 0

            home_wins = len(home_games[home_games["winner"] == team])
            home_losses = len(home_games) - home_wins

            away_wins = len(away_games[away_games["winner"] == team])
            away_losses = len(away_games) - away_wins

            rows.append(
                {
                    "team": team,
                    "opponent": opponent,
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

    matchup = pd.DataFrame(rows)

    matchup = matchup.sort_values(
        by=["team", "win_percentage", "point_difference"],
        ascending=[True, False, False],
    ).reset_index(drop=True)

    matchup.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nMATCHUP SUMMARY")
    print(matchup.head(40))

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()