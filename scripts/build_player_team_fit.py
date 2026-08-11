from pathlib import Path
import pandas as pd


PROCESSED_DIR = Path("data/processed")

TEAM_STYLE_FILE = PROCESSED_DIR / "team_style_profiles_2025_2026.csv"
PLAYER_ARCHETYPES_FILE = PROCESSED_DIR / "player_archetypes_2025_2026.csv"

OUTPUT_FILE = PROCESSED_DIR / "player_team_fit_scores_2025_2026.csv"


# Maps each possible team "need" label (from build_team_needs() in
# build_team_style_profiles.py) to the player-level archetype score that best
# measures a player's ability to address that need.
NEED_TO_SCORE_COLUMN = {
    "scoring": "scoring_archetype_score",
    "defense": "defense_archetype_score",
    "shooting": "shooting_archetype_score",
    "playmaking": "playmaking_archetype_score",
    "rebounding": "rebounding_archetype_score",
    "ball security": "low_turnover_role_score",
    "spacing": "spacing_archetype_score",
    "rim pressure": "rim_pressure_archetype_score",
    "discipline": "discipline_archetype_score",
    "depth": "low_minutes_impact_score",
}

# Needs are ranked 1-3 by build_team_needs(); weight the most pressing need
# most heavily when computing an overall fit score.
NEED_RANK_WEIGHTS = {
    "team_need_1": 0.5,
    "team_need_2": 0.3,
    "team_need_3": 0.2,
}

# A player is flagged as "possibly underused" only when the fit is genuinely
# strong (not just above-average) and they aren't already getting starter-level run.
UNDERUSED_PERCENTILE_THRESHOLD = 75

# Players in the top X% league-wide by all_around_score are considered
# "prominent" (already-known, obviously good players). Hidden-gem
# recommendations exclude these players so the fit engine surfaces genuine
# under-the-radar value instead of just re-stating who the league's stars are.
# NOTE: prominence is computed from player_archetypes_2025_2026.csv (built from
# box scores, covers all players who appeared in a game) rather than
# player_rankings_2025_2026.csv (built from player_season_stats_2025_2026.csv,
# which is currently missing ~half the league's players - see the data-quality
# note this surfaced). Using the rankings file here would wrongly label
# missing-from-season-stats players as "hidden gems" just due to a data gap.
PROMINENCE_PERCENTILE_THRESHOLD = 85


def add_percentile_columns(players, score_columns):
    """
    Converts each archetype score into a percentile rank (0-100) across
    THIS SEASON'S player pool only. This is still season-relative (see
    normalize_series note in the other build_* scripts) - a 90th percentile
    shooter this season is not guaranteed to be a 90th percentile shooter
    against a different season's field.
    """
    players = players.copy()

    for col in score_columns:
        percentile_col = f"{col}_percentile"
        players[percentile_col] = (players[col].rank(pct=True) * 100).round(1)

    return players


def compute_need_fit_score(row, need_columns):
    # Combine weights by the RESOLVED score column, not the raw need label.
    # This matters for two distinct cases:
    #   1) build_team_needs() pads teams with fewer than 3 real weaknesses by
    #      repeating "depth" in multiple need slots (e.g. need_2 == need_3 == "depth").
    #   2) Two different need labels can map to the same proxy column (e.g.
    #      "shooting" and "spacing" both use shooting_archetype_score).
    # Without this, the same percentile gets counted twice with two separate
    # weights, which silently inflates the fit score.
    column_weights = {}

    for need_field, weight in NEED_RANK_WEIGHTS.items():
        need_label = row[f"{need_field}_label"]

        if need_label not in NEED_TO_SCORE_COLUMN:
            continue

        score_col = NEED_TO_SCORE_COLUMN[need_label]
        column_weights[score_col] = column_weights.get(score_col, 0) + weight

    if not column_weights:
        return None

    total_weight = sum(column_weights.values())
    weighted_sum = sum(
        row[f"{score_col}_percentile"] * weight
        for score_col, weight in column_weights.items()
    )

    return round(weighted_sum / total_weight, 1)


def ordinal_suffix(n):
    n = int(n)
    if 11 <= (n % 100) <= 13:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def build_need_reason(row):
    # Dedupe by resolved score column so a repeated/overlapping need (see
    # compute_need_fit_score) is only reported once, with its combined
    # need labels, instead of printing the same percentile twice.
    seen_columns = {}

    for need_field in ["team_need_1", "team_need_2", "team_need_3"]:
        need_label = row[f"{need_field}_label"]

        if need_label not in NEED_TO_SCORE_COLUMN:
            continue

        score_col = NEED_TO_SCORE_COLUMN[need_label]

        if score_col not in seen_columns:
            seen_columns[score_col] = {"labels": [], "percentile": row[f"{score_col}_percentile"]}

        if need_label not in seen_columns[score_col]["labels"]:
            seen_columns[score_col]["labels"].append(need_label)

    reasons = []

    for score_col, info in seen_columns.items():
        percentile = info["percentile"]

        if percentile >= UNDERUSED_PERCENTILE_THRESHOLD:
            rounded = round(percentile)
            label_text = " / ".join(info["labels"])
            reasons.append(f"{label_text} ({rounded}{ordinal_suffix(rounded)} pct)")

    if not reasons:
        return "No standout need match"

    return "; ".join(reasons)


def main():
    teams = pd.read_csv(TEAM_STYLE_FILE)
    players = pd.read_csv(PLAYER_ARCHETYPES_FILE)

    needed_score_columns = sorted(set(NEED_TO_SCORE_COLUMN.values()))
    players = add_percentile_columns(players, needed_score_columns)

    # Prominence, for the hidden-gem filter: computed from all_around_score,
    # which comes from player_archetypes_2025_2026.csv (box-score derived,
    # covers all 199 players) rather than player_rankings_2025_2026.csv
    # (season-stats derived, currently missing ~half the league - see note
    # above PROMINENCE_PERCENTILE_THRESHOLD).
    players["all_around_percentile"] = (players["all_around_score"].rank(pct=True) * 100).round(1)
    players["is_prominent_player"] = players["all_around_percentile"] >= PROMINENCE_PERCENTILE_THRESHOLD
    players["prominence_tier"] = players["is_prominent_player"].map(
        {True: "Prominent (top-tier league performer)", False: "Under-the-radar"}
    )

    # Keep only the team fields relevant to the fit engine
    teams_small = teams[
        [
            "team_name",
            "team_need_1",
            "team_need_2",
            "team_need_3",
            "system_type",
            "overall_strength_score",
        ]
    ].rename(columns={"team_name": "target_team"})

    # Cross join every team with every player (full matrix)
    teams_small["_key"] = 1
    players["_key"] = 1

    matrix = teams_small.merge(players, on="_key", suffixes=("", "_player")).drop(columns="_key")

    # Rename the raw need columns so compute_need_fit_score can look them up cleanly
    matrix = matrix.rename(
        columns={
            "team_need_1": "team_need_1_label",
            "team_need_2": "team_need_2_label",
            "team_need_3": "team_need_3_label",
        }
    )

    matrix["need_fit_score"] = matrix.apply(
        lambda row: compute_need_fit_score(row, needed_score_columns), axis=1
    )

    matrix["fit_reason"] = matrix.apply(build_need_reason, axis=1)

    matrix["is_current_team"] = matrix["target_team"] == matrix["team_name"]

    matrix["underused_signal"] = ""
    current_team_rows = matrix["is_current_team"]
    strong_fit_rows = matrix["need_fit_score"] >= UNDERUSED_PERCENTILE_THRESHOLD
    low_minutes_rows = matrix["minutes_role"] != "High-Minute Player"

    matrix.loc[
        current_team_rows & strong_fit_rows & low_minutes_rows,
        "underused_signal",
    ] = "Possible underused player on current roster"

    matrix = matrix.sort_values(
        by=["target_team", "need_fit_score"],
        ascending=[True, False],
    ).reset_index(drop=True)

    matrix["team_fit_rank"] = matrix.groupby("target_team")["need_fit_score"].rank(
        method="min", ascending=False
    ).astype(int)

    # Hidden-gem rank: same idea as team_fit_rank, but restricted to players
    # who are (a) not already on this team and (b) not already a prominent,
    # widely-recognized player league-wide. This is what actually answers the
    # project's "find hidden value" goal, instead of just re-recommending the
    # same 3-4 obviously-great players to every team.
    hidden_gem_mask = (~matrix["is_current_team"]) & (~matrix["is_prominent_player"])
    hidden_subset = matrix[hidden_gem_mask].copy()
    hidden_subset["hidden_gem_rank"] = hidden_subset.groupby("target_team")["need_fit_score"].rank(
        method="min", ascending=False
    ).astype(int)

    matrix = matrix.merge(
        hidden_subset[["target_team", "player", "team_name", "hidden_gem_rank"]],
        on=["target_team", "player", "team_name"],
        how="left",
    )

    output = matrix[
        [
            "target_team",
            "team_fit_rank",
            "hidden_gem_rank",
            "need_fit_score",
            "fit_reason",
            "player",
            "team_name",
            "is_current_team",
            "prominence_tier",
            "underused_signal",
            "team_need_1_label",
            "team_need_2_label",
            "team_need_3_label",
            "primary_archetype",
            "secondary_archetype",
            "minutes_role",
            "starter_role",
            "avg_minutes",
            "ppg",
            "rpg",
            "apg",
            "spg",
            "bpg",
            "tov_pg",
            "avg_true_shooting",
            "avg_production_per_minute",
        ]
    ].rename(columns={"team_name": "player_current_team"})

    output.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nPLAYER-TEAM FIT SCORES (top 5 fits per team)")
    print(
        output[output["team_fit_rank"] <= 5][
            [
                "target_team",
                "team_fit_rank",
                "player",
                "player_current_team",
                "is_current_team",
                "need_fit_score",
                "fit_reason",
                "underused_signal",
            ]
        ].to_string(index=False)
    )

    underused = output[output["underused_signal"] != ""]
    print(f"\nPOSSIBLE UNDERUSED PLAYERS FOUND: {len(underused)}")
    if not underused.empty:
        print(
            underused[
                ["target_team", "player", "avg_minutes", "minutes_role", "need_fit_score"]
            ].drop_duplicates().to_string(index=False)
        )

    print("\nTOP HIDDEN-GEM FITS PER TEAM (excludes current roster + already-prominent players)")
    hidden_gems = output[output["hidden_gem_rank"] <= 3].sort_values(
        by=["target_team", "hidden_gem_rank"]
    )
    print(
        hidden_gems[
            ["target_team", "hidden_gem_rank", "player", "player_current_team", "need_fit_score", "fit_reason"]
        ].to_string(index=False)
    )

    print("\nSaved:")
    print(OUTPUT_FILE)
    print(f"Matrix shape: {output.shape}")


if __name__ == "__main__":
    main()
