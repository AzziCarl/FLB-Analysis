from pathlib import Path
import pandas as pd


RAW_DIR = Path("data/raw/realgm")
PROCESSED_DIR = Path("data/processed")
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

PLAYER_FILE = RAW_DIR / "realgm_lebanon_player_stats_2025_2026.csv"
TEAM_FILE = RAW_DIR / "realgm_lebanon_team_stats_2025_2026.csv"

PLAYER_OUTPUT = PROCESSED_DIR / "player_season_stats_2025_2026.csv"
TEAM_OUTPUT = PROCESSED_DIR / "team_season_stats_2025_2026.csv"


TEAM_ABBREVIATION_MAP = {
    "SPO": "Sporting Al Riyadi Beirut",
    "SAG": "Sagesse Al Hekmeh Beirut",
    "HOM": "Homenetmen Beirut",
    "ANT": "Antonine",
    "CEN": "Central Al Markaziyyah",
    "BC": "Beirut Club",
    "NSA": "Nadim Souaid Academy",
    "CHA": "Champville",
    "CHAL": "Chabeb El Batroun",
    "HOOP": "Hoops Club",
    "TAD": "Tadamon Zouk",
}


NUMERIC_COLUMNS = [
    "rank",
    "gp",
    "mpg",
    "ppg",
    "fgm",
    "fga",
    "fg_pct",
    "three_pm",
    "three_pa",
    "three_p_pct",
    "ftm",
    "fta",
    "ft_pct",
    "orb",
    "drb",
    "rpg",
    "apg",
    "spg",
    "bpg",
    "tov",
    "pf",
]


def clean_text_columns(df):
    df = df.copy()

    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()

    return df


def convert_numeric_columns(df):
    df = df.copy()

    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def process_player_stats():
    df = pd.read_csv(PLAYER_FILE)

    df = clean_text_columns(df)
    df = convert_numeric_columns(df)

    df["team_abbreviation"] = df["team"]
    df["team_name"] = df["team_abbreviation"].map(TEAM_ABBREVIATION_MAP)

    missing_teams = df[df["team_name"].isna()]["team_abbreviation"].unique()

    if len(missing_teams) > 0:
        print("WARNING: Missing team mappings:")
        print(missing_teams)

    df = df[
        [
            "season",
            "league",
            "rank",
            "player",
            "team_abbreviation",
            "team_name",
            "gp",
            "mpg",
            "ppg",
            "fgm",
            "fga",
            "fg_pct",
            "three_pm",
            "three_pa",
            "three_p_pct",
            "ftm",
            "fta",
            "ft_pct",
            "orb",
            "drb",
            "rpg",
            "apg",
            "spg",
            "bpg",
            "tov",
            "pf",
            "source",
        ]
    ]

    df.to_csv(PLAYER_OUTPUT, index=False, encoding="utf-8-sig")

    return df


def process_team_stats():
    df = pd.read_csv(TEAM_FILE)

    df = clean_text_columns(df)
    df = convert_numeric_columns(df)

    df = df.rename(columns={"team": "team_name"})

    df = df[
        [
            "season",
            "league",
            "stat_type",
            "split",
            "rank",
            "team_name",
            "gp",
            "mpg",
            "ppg",
            "fgm",
            "fga",
            "fg_pct",
            "three_pm",
            "three_pa",
            "three_p_pct",
            "ftm",
            "fta",
            "ft_pct",
            "orb",
            "drb",
            "rpg",
            "apg",
            "spg",
            "bpg",
            "tov",
            "pf",
            "source",
        ]
    ]

    df.to_csv(TEAM_OUTPUT, index=False, encoding="utf-8-sig")

    return df


def main():
    print("Processing player stats...")
    player_df = process_player_stats()
    print(f"Saved: {PLAYER_OUTPUT}")
    print(player_df.shape)

    print("\nProcessing team stats...")
    team_df = process_team_stats()
    print(f"Saved: {TEAM_OUTPUT}")
    print(team_df.shape)

    print("\nChecking player team mappings:")
    print(player_df[["team_abbreviation", "team_name"]].drop_duplicates().sort_values("team_abbreviation"))

    print("\nDone.")


if __name__ == "__main__":
    main()