from pathlib import Path
import pandas as pd


PROCESSED_DIR = Path("data/processed")

STANDINGS_FILE = PROCESSED_DIR / "standings_2025_2026.csv"
TEAM_STATS_FILE = PROCESSED_DIR / "team_season_stats_2025_2026.csv"

OUTPUT_FILE = PROCESSED_DIR / "team_profiles_2025_2026.csv"


def main():
    standings = pd.read_csv(STANDINGS_FILE)
    team_stats = pd.read_csv(TEAM_STATS_FILE)

    standings = standings.rename(columns={"team": "team_name"})

    team_stats_small = team_stats[
        [
            "team_name",
            "ppg",
            "fg_pct",
            "three_p_pct",
            "ft_pct",
            "rpg",
            "apg",
            "spg",
            "bpg",
            "tov",
            "pf",
        ]
    ].copy()

    team_stats_small = team_stats_small.rename(
        columns={
            "ppg": "realgm_ppg",
            "fg_pct": "realgm_fg_pct",
            "three_p_pct": "realgm_three_p_pct",
            "ft_pct": "realgm_ft_pct",
            "rpg": "realgm_rpg",
            "apg": "realgm_apg",
            "spg": "realgm_spg",
            "bpg": "realgm_bpg",
            "tov": "realgm_tov",
            "pf": "realgm_pf",
        }
    )

    profiles = standings.merge(team_stats_small, on="team_name", how="left")

    profiles.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nTEAM PROFILES")
    print(profiles)

    print("\nMISSING TEAM STATS AFTER MERGE")
    print(profiles[profiles["realgm_ppg"].isna()][["team_name"]])

    print("\nSaved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()