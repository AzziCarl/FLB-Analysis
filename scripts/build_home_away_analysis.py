from pathlib import Path
import pandas as pd


PROCESSED_DIR = Path("data/processed")

GAME_FILE = PROCESSED_DIR / "game_results_2025_2026.csv"
OUTPUT_FILE = PROCESSED_DIR / "home_away_analysis_2025_2026.csv"


def main():
    games = pd.read_csv(GAME_FILE)

    teams = sorted(set(games["home_team"]).union(set(games["away_team"])))

    rows = []

    for team in teams:
        home_games = games[games["home_team"] == team]
        away_games = games[games["away_team"] == team]

        home_played = len(home_games)
        away_played = len(away_games)

        home_wins = len(home_games[home_games["winner"] == team])
        home_losses = home_played - home_wins

        away_wins = len(away_games[away_games["winner"] == team])
        away_losses = away_played - away_wins

        home_points_for = home_games["home_score"].sum()
        home_points_against = home_games["away_score"].sum()

        away_points_for = away_games["away_score"].sum()
        away_points_against = away_games["home_score"].sum()

        home_point_diff = home_points_for - home_points_against
        away_point_diff = away_points_for - away_points_against

        home_win_pct = home_wins / home_played if home_played > 0 else 0
        away_win_pct = away_wins / away_played if away_played > 0 else 0

        home_pf_pg = home_points_for / home_played if home_played > 0 else 0
        home_pa_pg = home_points_against / home_played if home_played > 0 else 0

        away_pf_pg = away_points_for / away_played if away_played > 0 else 0
        away_pa_pg = away_points_against / away_played if away_played > 0 else 0

        home_pd_pg = home_point_diff / home_played if home_played > 0 else 0
        away_pd_pg = away_point_diff / away_played if away_played > 0 else 0

        home_advantage_score = home_pd_pg - away_pd_pg

        rows.append(
            {
                "team": team,
                "home_played": home_played,
                "home_wins": home_wins,
                "home_losses": home_losses,
                "home_win_percentage": round(home_win_pct, 3),
                "home_points_for_per_game": round(home_pf_pg, 2),
                "home_points_against_per_game": round(home_pa_pg, 2),
                "home_point_difference_per_game": round(home_pd_pg, 2),

                "away_played": away_played,
                "away_wins": away_wins,
                "away_losses": away_losses,
                "away_win_percentage": round(away_win_pct, 3),
                "away_points_for_per_game": round(away_pf_pg, 2),
                "away_points_against_per_game": round(away_pa_pg, 2),
                "away_point_difference_per_game": round(away_pd_pg, 2),

                "home_advantage_score": round(home_advantage_score, 2),
            }
        )

    analysis = pd.DataFrame(rows)

    analysis = analysis.sort_values(
        by=["home_advantage_score", "home_win_percentage", "home_point_difference_per_game"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    analysis.insert(0, "home_away_rank", analysis.index + 1)

    analysis.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nHOME / AWAY ANALYSIS")
    print(analysis)

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()