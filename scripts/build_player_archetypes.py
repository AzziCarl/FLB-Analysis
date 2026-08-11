from pathlib import Path
import pandas as pd

from utils import normalize_series


PROCESSED_DIR = Path("data/processed")

BOX_FILE = PROCESSED_DIR / "player_game_boxscores_clean_2025_2026.csv"
SEASON_FILE = PROCESSED_DIR / "player_season_stats_2025_2026.csv"

OUTPUT_FILE = PROCESSED_DIR / "player_archetypes_2025_2026.csv"


def label_high_medium_low(value):
    if value >= 0.67:
        return "High"
    elif value >= 0.34:
        return "Medium"
    else:
        return "Low"


def choose_primary_archetype(row):
    scores = {
        "Efficient Scorer": row["scoring_archetype_score"],
        "Shooter": row["shooting_archetype_score"],
        "Playmaker": row["playmaking_archetype_score"],
        "Rebounder": row["rebounding_archetype_score"],
        "Defensive Activity Player": row["defense_archetype_score"],
        "Low-Minutes High-Impact": row["low_minutes_impact_score"],
        "Low-Turnover Role Player": row["low_turnover_role_score"],
        "All-Around Contributor": row["all_around_score"],
    }

    best = max(scores, key=scores.get)
    return best


def choose_secondary_archetype(row):
    scores = {
        "Efficient Scorer": row["scoring_archetype_score"],
        "Shooter": row["shooting_archetype_score"],
        "Playmaker": row["playmaking_archetype_score"],
        "Rebounder": row["rebounding_archetype_score"],
        "Defensive Activity Player": row["defense_archetype_score"],
        "Low-Minutes High-Impact": row["low_minutes_impact_score"],
        "Low-Turnover Role Player": row["low_turnover_role_score"],
        "All-Around Contributor": row["all_around_score"],
    }

    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    if len(sorted_scores) >= 2:
        return sorted_scores[1][0]

    return None


def main():
    box = pd.read_csv(BOX_FILE)
    season = pd.read_csv(SEASON_FILE)

    # Keep real player rows with actual playing time
    box = box[
        (box["minutes_decimal"].notna()) &
        (box["minutes_decimal"] > 0)
    ].copy()

    grouped = box.groupby(["player", "team_from_url"], as_index=False).agg(
        games_played=("game_id", "nunique"),
        avg_minutes=("minutes_decimal", "mean"),
        total_minutes=("minutes_decimal", "sum"),

        ppg=("points", "mean"),
        rpg=("rebounds", "mean"),
        apg=("assists", "mean"),
        spg=("steals", "mean"),
        bpg=("blocks", "mean"),
        tov_pg=("turnovers", "mean"),
        fouls_pg=("fouls", "mean"),

        avg_true_shooting=("true_shooting_pct", "mean"),
        avg_production_per_minute=("production_per_minute", "mean"),
        avg_simple_game_score=("simple_game_score", "mean"),

        total_points=("points", "sum"),
        total_rebounds=("rebounds", "sum"),
        total_assists=("assists", "sum"),
        total_steals=("steals", "sum"),
        total_blocks=("blocks", "sum"),
        total_turnovers=("turnovers", "sum"),
        total_fouls=("fouls", "sum"),

        fgm=("fgm", "sum"),
        fga=("fga", "sum"),
        three_pm=("three_pm", "sum"),
        three_pa=("three_pa", "sum"),
        ftm=("ftm", "sum"),
        fta=("fta", "sum"),

        starts=("game_started", "sum"),
    )

    grouped = grouped.rename(columns={"team_from_url": "team_name"})

    grouped["fg_pct"] = grouped["fgm"] / grouped["fga"].replace(0, pd.NA)
    grouped["three_p_pct"] = grouped["three_pm"] / grouped["three_pa"].replace(0, pd.NA)
    grouped["ft_pct"] = grouped["ftm"] / grouped["fta"].replace(0, pd.NA)

    grouped["three_point_rate"] = grouped["three_pa"] / grouped["fga"].replace(0, pd.NA)
    grouped["assist_turnover_ratio"] = grouped["total_assists"] / grouped["total_turnovers"].replace(0, 0.1)

    grouped["defensive_activity_pg"] = grouped["spg"] + grouped["bpg"]
    grouped["defensive_activity_per_min"] = (
        grouped["total_steals"] + grouped["total_blocks"]
    ) / grouped["total_minutes"].replace(0, pd.NA)

    grouped["rebounds_per_min"] = grouped["total_rebounds"] / grouped["total_minutes"].replace(0, pd.NA)
    grouped["assists_per_min"] = grouped["total_assists"] / grouped["total_minutes"].replace(0, pd.NA)
    grouped["points_per_min"] = grouped["total_points"] / grouped["total_minutes"].replace(0, pd.NA)

    grouped["starter_rate"] = grouped["starts"] / grouped["games_played"].replace(0, pd.NA)

    # Raw metrics for dedicated spacing / rim-pressure / discipline scores.
    # These previously had no player-level metric and were approximated in the
    # fit engine using shooting/scoring/turnover proxies - these are the real ones.
    grouped["free_throw_rate"] = grouped["fta"] / grouped["fga"].replace(0, pd.NA)
    grouped["fouls_per_min"] = grouped["total_fouls"] / grouped["total_minutes"].replace(0, pd.NA)

    # Minimum sample filter
    grouped = grouped[
        (grouped["games_played"] >= 3) &
        (grouped["avg_minutes"] >= 5)
    ].copy()

    # Normalize indicators
    grouped["scoring_score"] = normalize_series(grouped["ppg"])
    grouped["points_per_min_score"] = normalize_series(grouped["points_per_min"])
    grouped["shooting_efficiency_score"] = normalize_series(grouped["avg_true_shooting"].fillna(0))
    grouped["three_point_volume_score"] = normalize_series(grouped["three_pa"])
    grouped["three_point_accuracy_score"] = normalize_series(grouped["three_p_pct"].fillna(0))

    grouped["playmaking_score"] = normalize_series(grouped["apg"])
    grouped["assist_security_score"] = normalize_series(grouped["assist_turnover_ratio"])

    grouped["rebounding_score"] = normalize_series(grouped["rpg"])
    grouped["rebounding_per_min_score"] = normalize_series(grouped["rebounds_per_min"])

    grouped["defense_score"] = normalize_series(grouped["defensive_activity_pg"])
    grouped["defense_per_min_score"] = normalize_series(grouped["defensive_activity_per_min"])

    grouped["production_per_min_score"] = normalize_series(grouped["avg_production_per_minute"].fillna(0))
    grouped["low_minutes_score"] = 1 - normalize_series(grouped["avg_minutes"])
    grouped["low_turnover_score"] = 1 - normalize_series(grouped["tov_pg"])

    # Dedicated indicators for spacing, rim pressure, and discipline (previously
    # only approximated via proxy columns in the fit engine).
    grouped["free_throw_rate_score"] = normalize_series(grouped["free_throw_rate"].fillna(0))
    grouped["discipline_score"] = 1 - normalize_series(grouped["fouls_per_min"].fillna(grouped["fouls_per_min"].max()))

    grouped["all_around_raw"] = (
        grouped["ppg"]
        + grouped["rpg"]
        + grouped["apg"]
        + grouped["spg"]
        + grouped["bpg"]
        - grouped["tov_pg"]
    )

    grouped["all_around_base_score"] = normalize_series(grouped["all_around_raw"])

    # Archetype scores
    grouped["scoring_archetype_score"] = (
        grouped["scoring_score"] * 0.45
        + grouped["points_per_min_score"] * 0.25
        + grouped["shooting_efficiency_score"] * 0.30
    )

    grouped["shooting_archetype_score"] = (
        grouped["three_point_accuracy_score"] * 0.45
        + grouped["three_point_volume_score"] * 0.25
        + grouped["shooting_efficiency_score"] * 0.30
    )

    # Spacing: distinct from "Shooter" archetype above - this measures whether a
    # player reliably stretches the floor (high 3PT rate + volume), weighted
    # more toward willingness/rate to shoot from three than overall efficiency.
    grouped["spacing_archetype_score"] = (
        normalize_series(grouped["three_point_rate"].fillna(0)) * 0.55
        + grouped["three_point_volume_score"] * 0.25
        + grouped["three_point_accuracy_score"] * 0.20
    )

    # Rim pressure: measures whether a player draws fouls / attacks the rim,
    # via free-throw rate (FTA/FGA) plus actually converting those free throws.
    grouped["rim_pressure_archetype_score"] = (
        grouped["free_throw_rate_score"] * 0.65
        + normalize_series(grouped["ft_pct"].fillna(0)) * 0.35
    )

    grouped["playmaking_archetype_score"] = (
        grouped["playmaking_score"] * 0.60
        + grouped["assist_security_score"] * 0.40
    )

    grouped["rebounding_archetype_score"] = (
        grouped["rebounding_score"] * 0.60
        + grouped["rebounding_per_min_score"] * 0.40
    )

    grouped["defense_archetype_score"] = (
        grouped["defense_score"] * 0.55
        + grouped["defense_per_min_score"] * 0.45
    )

    grouped["low_minutes_impact_score"] = (
        grouped["production_per_min_score"] * 0.55
        + grouped["low_minutes_score"] * 0.30
        + grouped["shooting_efficiency_score"] * 0.15
    )

    grouped["low_turnover_role_score"] = (
        grouped["low_turnover_score"] * 0.45
        + grouped["shooting_efficiency_score"] * 0.25
        + grouped["defense_score"] * 0.15
        + grouped["playmaking_score"] * 0.15
    )

    grouped["all_around_score"] = (
        grouped["all_around_base_score"] * 0.60
        + grouped["shooting_efficiency_score"] * 0.20
        + grouped["low_turnover_score"] * 0.20
    )

    # Discipline: fewer fouls per minute played = more disciplined. Uses
    # per-minute rate (not per-game) so bench players aren't unfairly flattered
    # just for playing fewer minutes.
    grouped["discipline_archetype_score"] = grouped["discipline_score"]

    score_cols = [
        "scoring_archetype_score",
        "shooting_archetype_score",
        "spacing_archetype_score",
        "rim_pressure_archetype_score",
        "playmaking_archetype_score",
        "rebounding_archetype_score",
        "defense_archetype_score",
        "discipline_archetype_score",
        "low_minutes_impact_score",
        "low_turnover_role_score",
        "all_around_score",
    ]

    for col in score_cols:
        grouped[col] = grouped[col].round(3)

    grouped["primary_archetype"] = grouped.apply(choose_primary_archetype, axis=1)
    grouped["secondary_archetype"] = grouped.apply(choose_secondary_archetype, axis=1)

    grouped["minutes_role"] = grouped["avg_minutes"].apply(
        lambda x: "Low-Minute Player" if x < 15 else "Rotation Player" if x < 25 else "High-Minute Player"
    )

    grouped["starter_role"] = grouped["starter_rate"].apply(
        lambda x: "Mostly Starter" if x >= 0.60 else "Mixed Role" if x >= 0.25 else "Mostly Bench"
    )

    round_cols = [
        "avg_minutes",
        "ppg",
        "rpg",
        "apg",
        "spg",
        "bpg",
        "tov_pg",
        "avg_true_shooting",
        "avg_production_per_minute",
        "fg_pct",
        "three_p_pct",
        "ft_pct",
        "three_point_rate",
        "assist_turnover_ratio",
        "points_per_min",
        "rebounds_per_min",
        "assists_per_min",
        "defensive_activity_per_min",
        "starter_rate",
        "free_throw_rate",
        "fouls_per_min",
    ]

    for col in round_cols:
        if col in grouped.columns:
            grouped[col] = pd.to_numeric(grouped[col], errors="coerce")
            grouped[col] = grouped[col].round(3)

    output = grouped[
        [
            "player",
            "team_name",
            "games_played",
            "avg_minutes",
            "minutes_role",
            "starter_role",
            "starter_rate",

            "primary_archetype",
            "secondary_archetype",

            "ppg",
            "rpg",
            "apg",
            "spg",
            "bpg",
            "tov_pg",

            "fg_pct",
            "three_p_pct",
            "ft_pct",
            "three_point_rate",
            "free_throw_rate",
            "fouls_per_min",
            "avg_true_shooting",
            "assist_turnover_ratio",

            "avg_production_per_minute",
            "points_per_min",
            "rebounds_per_min",
            "assists_per_min",
            "defensive_activity_per_min",

            "scoring_archetype_score",
            "shooting_archetype_score",
            "spacing_archetype_score",
            "rim_pressure_archetype_score",
            "discipline_archetype_score",
            "playmaking_archetype_score",
            "rebounding_archetype_score",
            "defense_archetype_score",
            "low_minutes_impact_score",
            "low_turnover_role_score",
            "all_around_score",
        ]
    ].copy()

    output = output.sort_values(
        by=["low_minutes_impact_score", "avg_production_per_minute", "avg_true_shooting"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    output.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nPLAYER ARCHETYPES")
    print(
        output[
            [
                "player",
                "team_name",
                "avg_minutes",
                "minutes_role",
                "starter_role",
                "primary_archetype",
                "secondary_archetype",
                "low_minutes_impact_score",
                "avg_production_per_minute",
                "avg_true_shooting",
            ]
        ].head(40)
    )

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()