from pathlib import Path
import pandas as pd


PROCESSED_DIR = Path("data/processed")
REPORT_DIR = Path("reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

STANDINGS_FILE = PROCESSED_DIR / "standings_2025_2026.csv"
POWER_FILE = PROCESSED_DIR / "team_power_rankings_2025_2026.csv"
PLAYERS_FILE = PROCESSED_DIR / "player_rankings_2025_2026.csv"
EFFICIENCY_FILE = PROCESSED_DIR / "player_efficiency_rankings_2025_2026.csv"
STRENGTHS_FILE = PROCESSED_DIR / "team_strengths_2025_2026.csv"
HOME_AWAY_FILE = PROCESSED_DIR / "home_away_analysis_2025_2026.csv"
MATCHUP_FILE = PROCESSED_DIR / "matchup_summary_2025_2026.csv"
FIT_FILE = PROCESSED_DIR / "player_team_fit_scores_2025_2026.csv"

OUTPUT_FILE = REPORT_DIR / "flb_analysis_report_2025_2026.txt"


def section(title):
    return "\n" + "=" * 80 + f"\n{title}\n" + "=" * 80 + "\n"


def df_to_text(df, columns=None, rows=10):
    if columns:
        df = df[columns]
    return df.head(rows).to_string(index=False)


def main():
    standings = pd.read_csv(STANDINGS_FILE)
    power = pd.read_csv(POWER_FILE)
    players = pd.read_csv(PLAYERS_FILE)
    efficiency = pd.read_csv(EFFICIENCY_FILE)
    strengths = pd.read_csv(STRENGTHS_FILE)
    home_away = pd.read_csv(HOME_AWAY_FILE)
    matchup = pd.read_csv(MATCHUP_FILE)
    fit = pd.read_csv(FIT_FILE)

    report = ""

    report += section("FLB ANALYSIS REPORT 2025-2026")

    report += "This report summarizes the current Lebanese Division A data collected from RealGM.\n"
    report += (
        "\nNOTE: All 'score' and 'tier' fields (e.g. offense_score, overall_league_tier) "
        "are normalized RELATIVE TO THIS SEASON'S TEAMS ONLY. A team labeled 'Elite' is "
        "top of this season's field, not an objective/historical benchmark, and these "
        "values are not directly comparable across different seasons.\n"
    )

    report += section("TOP TEAMS BY STANDINGS")
    report += df_to_text(
        standings,
        [
            "rank",
            "team",
            "wins",
            "losses",
            "win_percentage",
            "points_for_per_game",
            "points_against_per_game",
            "point_difference_per_game",
        ],
        12,
    )

    report += section("TEAM POWER RANKINGS")
    report += df_to_text(
        power,
        [
            "power_rank",
            "team_name",
            "power_score",
            "wins",
            "losses",
            "point_difference_per_game",
        ],
        12,
    )

    report += section("TOP PLAYER RANKINGS")
    report += df_to_text(
        players,
        [
            "player_rank",
            "player",
            "team_name",
            "player_score",
            "gp",
            "mpg",
            "ppg",
            "rpg",
            "apg",
        ],
        15,
    )

    report += section("TOP PLAYER EFFICIENCY RANKINGS")
    report += df_to_text(
        efficiency,
        [
            "efficiency_rank",
            "player",
            "team_name",
            "efficiency_score",
            "production_per_minute",
            "assist_turnover_ratio",
            "ppg",
            "rpg",
            "apg",
        ],
        15,
    )

    report += section("STRONGEST OFFENSES")
    report += df_to_text(
        strengths.sort_values("offense_score", ascending=False),
        [
            "team_name",
            "offense_score",
            "offense_league_tier",
            "points_for_per_game",
            "shooting_score",
            "ball_movement_score",
        ],
        12,
    )

    report += section("STRONGEST DEFENSES")
    report += df_to_text(
        strengths.sort_values("defense_score", ascending=False),
        [
            "team_name",
            "defense_score",
            "defense_league_tier",
            "points_against_per_game",
            "defensive_activity_score",
        ],
        12,
    )

    report += section("HOME ADVANTAGE")
    report += df_to_text(
        home_away,
        [
            "home_away_rank",
            "team",
            "home_win_percentage",
            "away_win_percentage",
            "home_point_difference_per_game",
            "away_point_difference_per_game",
            "home_advantage_score",
        ],
        12,
    )

    report += section("BEST MATCHUP RECORDS")
    report += df_to_text(
        matchup.sort_values(
            by=["win_percentage", "point_difference_per_game"],
            ascending=[False, False],
        ),
        [
            "team",
            "opponent",
            "games_played",
            "wins",
            "losses",
            "win_percentage",
            "point_difference_per_game",
        ],
        20,
    )

    report += section("TOP PLAYER-TEAM FIT: BEST EXTERNAL TARGETS PER TEAM")
    report += (
        "For each team, the players (not already on that roster) whose skill set best "
        "matches that team's current top needs. 'need_fit_score' is 0-100, weighted "
        "by the team's #1/#2/#3 needs (50/30/20). This is a fit signal based on "
        "statistical archetype match, not a scouting or medical/character evaluation - "
        "use it as a shortlist starting point, not a final recommendation.\n"
    )

    external_targets = fit[~fit["is_current_team"]].copy()
    external_targets = external_targets.sort_values(
        by=["target_team", "need_fit_score"], ascending=[True, False]
    )
    top_external = external_targets.groupby("target_team").head(3)

    report += df_to_text(
        top_external,
        [
            "target_team",
            "player",
            "player_current_team",
            "need_fit_score",
            "fit_reason",
        ],
        rows=len(top_external),
    )

    report += section("POSSIBLE UNDERUSED PLAYERS (CURRENT ROSTER SIGNAL)")
    report += (
        "Players who fit a strong need on their OWN current team (75th+ percentile) "
        "but are not yet in a high-minutes role there. Worth a second look for "
        "expanded minutes or role changes - not a guarantee they will produce at a "
        "higher volume.\n"
    )

    underused = fit[fit["underused_signal"].notna()].drop_duplicates(
        subset=["player", "player_current_team"]
    )
    underused = underused.sort_values("need_fit_score", ascending=False)

    if underused.empty:
        report += "\nNo underused-player signals found in the current data.\n"
    else:
        report += df_to_text(
            underused,
            [
                "player",
                "player_current_team",
                "avg_minutes",
                "minutes_role",
                "starter_role",
                "need_fit_score",
                "fit_reason",
            ],
            rows=len(underused),
        )

    OUTPUT_FILE.write_text(report, encoding="utf-8")

    print("\nReport saved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()