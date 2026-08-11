from pathlib import Path
import pandas as pd
import re


PROCESSED_DIR = Path("data/processed")

INPUT_FILE = PROCESSED_DIR / "player_game_boxscores_2025_2026.csv"
OUTPUT_FILE = PROCESSED_DIR / "player_game_boxscores_clean_2025_2026.csv"


def minutes_to_decimal(value):
    if pd.isna(value):
        return None

    value = str(value).strip()

    if value == "" or value.lower() == "nan":
        return None

    if ":" in value:
        parts = value.split(":")
        minutes = int(parts[0])
        seconds = int(parts[1])
        return round(minutes + seconds / 60, 2)

    try:
        return float(value)
    except ValueError:
        return None


def split_made_attempted(value):
    if pd.isna(value):
        return pd.Series([None, None])

    value = str(value).strip()

    match = re.search(r"(\d+)\s*-\s*(\d+)", value)

    if not match:
        return pd.Series([None, None])

    made = int(match.group(1))
    attempted = int(match.group(2))

    return pd.Series([made, attempted])


def main():
    df = pd.read_csv(INPUT_FILE)

    df["player"] = df["player"].astype(str).str.strip()

    df = df[
        (df["player"].str.lower() != "team") &
        (df["player"].str.lower() != "totals") &
        (df["player"].str.lower() != "team totals")
    ].copy()

    df["minutes_decimal"] = df["minutes"].apply(minutes_to_decimal)

    df[["fgm", "fga"]] = df["fgm_a"].apply(split_made_attempted)
    df[["three_pm", "three_pa"]] = df["three_pm_a"].apply(split_made_attempted)
    df[["ftm", "fta"]] = df["ftm_a"].apply(split_made_attempted)

    numeric_cols = [
        "rank",
        "fic",
        "off",
        "def",
        "rpg_total",
        "assists",
        "fouls",
        "steals",
        "turnovers",
        "blocks",
        "points",
        "minutes_decimal",
        "fgm",
        "fga",
        "three_pm",
        "three_pa",
        "ftm",
        "fta",
    ]

    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df["rebounds"] = df["rpg_total"]

    df["fg_pct_game"] = df["fgm"] / df["fga"].replace(0, pd.NA)
    df["three_p_pct_game"] = df["three_pm"] / df["three_pa"].replace(0, pd.NA)
    df["ft_pct_game"] = df["ftm"] / df["fta"].replace(0, pd.NA)

    df["true_shooting_attempts"] = df["fga"] + 0.44 * df["fta"]
    df["true_shooting_pct"] = df["points"] / (2 * df["true_shooting_attempts"].replace(0, pd.NA))

    df["simple_game_score"] = (
        df["points"]
        + df["rebounds"]
        + df["assists"]
        + df["steals"]
        + df["blocks"]
        - df["turnovers"]
    )

    df["production_per_minute"] = df["simple_game_score"] / df["minutes_decimal"].replace(0, pd.NA)

    df["game_started"] = df["status"].astype(str).str.lower().eq("starter")

    final_cols = [
        "season",
        "league",
        "game_id",
        "game_date",
        "matchup_slug",
        "home_away",
        "team_from_url",
        "opponent_from_url",
        "player",
        "status",
        "game_started",
        "pos",
        "minutes",
        "minutes_decimal",
        "fgm",
        "fga",
        "fg_pct_game",
        "three_pm",
        "three_pa",
        "three_p_pct_game",
        "ftm",
        "fta",
        "ft_pct_game",
        "points",
        "rebounds",
        "assists",
        "steals",
        "blocks",
        "turnovers",
        "fouls",
        "fic",
        "off",
        "def",
        "true_shooting_pct",
        "simple_game_score",
        "production_per_minute",
        "source",
    ]

    existing_cols = [col for col in final_cols if col in df.columns]
    df = df[existing_cols]

    df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nSaved clean boxscores:")
    print(OUTPUT_FILE)
    print(df.shape)

    print("\nColumns:")
    print(list(df.columns))

    print("\nTop 20 game scores:")
    print(
        df[
            [
                "game_date",
                "team_from_url",
                "player",
                "minutes_decimal",
                "points",
                "rebounds",
                "assists",
                "steals",
                "blocks",
                "turnovers",
                "simple_game_score",
                "true_shooting_pct",
            ]
        ]
        .sort_values("simple_game_score", ascending=False)
        .head(20)
    )


if __name__ == "__main__":
    main()