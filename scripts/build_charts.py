"""
Generates the visual charts for the FLB analysis HTML report:
  1. Scatter: Avg Minutes vs Production/Min (colored by minutes_role) - "hidden gems"
  2. Scatter: Assist/Turnover Ratio vs Points/Min, colored by primary_archetype
  3. Heatmap: win-correlation metrics vs win_percentage
  4. Radar (small multiples): teams ranked #2, #3, #4 - team style profile vs
     their own roster's average matching player-archetype scores

Saved as standalone PNGs into reports/charts/, then base64-embedded into the
HTML report by generate_html_report.py so the report stays a single
self-contained file.
"""

import base64
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


PROCESSED_DIR = Path("data/processed")
CHART_DIR = Path("reports/charts")
CHART_DIR.mkdir(parents=True, exist_ok=True)

ARCHETYPES_FILE = PROCESSED_DIR / "player_archetypes_2025_2026.csv"
CORR_FILE = PROCESSED_DIR / "win_correlation_analysis_2025_2026.csv"
STRENGTHS_FILE = PROCESSED_DIR / "team_strengths_2025_2026.csv"
STYLE_FILE = PROCESSED_DIR / "team_style_profiles_2025_2026.csv"

# Basketball-court palette to match the HTML report's theme
INK = "#1B1F23"
PAPER = "#F3F0E7"
HARDWOOD = "#C1571B"
AMBER = "#E8A33D"
COURT_LINE = "#2F4858"
CHALK = "#F7F5EF"
LINE = "#D2CBBA"
GOOD = "#3D7A4F"
BAD = "#A63A3A"

ARCHETYPE_COLORS = {
    "Efficient Scorer": "#C1571B",
    "Shooter": "#E8A33D",
    "Playmaker": "#2F4858",
    "Rebounder": "#6B4C93",
    "Defensive Activity Player": "#3D7A4F",
    "Low-Minutes High-Impact": "#A63A3A",
    "Low-Turnover Role Player": "#8C7853",
    "All-Around Contributor": "#4A7A8C",
}

MINUTES_ROLE_COLORS = {
    "Low-Minute Player": "#B7AC93",
    "Rotation Player": "#E8A33D",
    "High-Minute Player": "#C1571B",
}


def style_ax(ax):
    ax.set_facecolor(PAPER)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    for spine in ["left", "bottom"]:
        ax.spines[spine].set_color(LINE)
    ax.tick_params(colors=INK, labelsize=9)
    ax.grid(True, color=LINE, linewidth=0.6, alpha=0.6)
    ax.set_axisbelow(True)


def fig_to_base64(fig):
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def chart_minutes_vs_production(archetypes):
    """Scatter #4: Avg minutes vs production-per-minute - surfaces hidden gems
    (high production, low minutes) in the top-left. Restricted to Low-Minute
    and Rotation players only - High-Minute (already-established) players are
    excluded since the point of this chart is to surface under-the-radar value,
    not to show players who are already getting starter-level run."""
    # Anomaly exclusions: known statistical outliers that distort the "hidden
    # gem" story for this specific chart (e.g. a tiny, unrepresentative sample
    # of minutes producing an inflated per-minute rate).
    CHART_EXCLUSIONS = ["Wael Arakji"]
    archetypes = archetypes[~archetypes["player"].isin(CHART_EXCLUSIONS)].copy()
    archetypes = archetypes[archetypes["minutes_role"].isin(["Low-Minute Player", "Rotation Player"])].copy()

    fig, ax = plt.subplots(figsize=(8, 6))

    for role, color in MINUTES_ROLE_COLORS.items():
        subset = archetypes[archetypes["minutes_role"] == role]
        if subset.empty:
            continue
        ax.scatter(
            subset["avg_minutes"], subset["avg_production_per_minute"],
            label=role, color=color, s=45, alpha=0.85, edgecolors="white", linewidths=0.5,
        )

    # Label the standout hidden gems: top 8 by production_per_minute among
    # this Low-Minute/Rotation-only pool. Sort by x-position and alternate
    # vertical offset direction whenever two labels are close in x, so nearby
    # points don't get overlapping text.
    candidates = archetypes.nlargest(8, "avg_production_per_minute")
    candidates = candidates.sort_values("avg_minutes").reset_index(drop=True)

    placed_x = []
    toggle = 1
    for _, row in candidates.iterrows():
        x, y = row["avg_minutes"], row["avg_production_per_minute"]
        close_by = any(abs(x - px) < 3.5 for px in placed_x)
        if close_by:
            dy = 14 * toggle
            toggle *= -1
        else:
            dy = 6
        placed_x.append(x)
        ax.annotate(
            row["player"], (x, y),
            fontsize=7.5, color=INK, xytext=(5, dy), textcoords="offset points",
        )

    style_ax(ax)
    ax.set_xlabel("Avg Minutes / Game", fontsize=10, color=INK)
    ax.set_ylabel("Production per Minute", fontsize=10, color=INK)
    ax.set_title("Minutes vs. Production per Minute\nLow-Minute & Rotation Players Only (possible hidden gems)", fontsize=12, color=INK, pad=12)
    ax.legend(loc="upper right", frameon=False, fontsize=8.5)

    return fig_to_base64(fig)


def chart_assist_turnover_vs_scoring(archetypes):
    """Scatter #5: Assist/Turnover ratio vs Points/Min, colored by primary archetype.
    Restricted to the top 30 most efficient players (by production per minute)
    since the full 199-player field was too noisy to read."""
    top_efficient = archetypes.nlargest(30, "avg_production_per_minute").copy()

    fig, ax = plt.subplots(figsize=(8.5, 7))

    # Cap the ratio for display so 1-2 extreme outliers (very low TOV) don't
    # crush the rest of the scatter into a corner
    top_efficient["assist_turnover_ratio_capped"] = top_efficient["assist_turnover_ratio"].clip(upper=8)

    for archetype, color in ARCHETYPE_COLORS.items():
        subset = top_efficient[top_efficient["primary_archetype"] == archetype]
        if subset.empty:
            continue
        ax.scatter(
            subset["assist_turnover_ratio_capped"], subset["points_per_min"],
            label=archetype, color=color, s=70, alpha=0.9, edgecolors="white", linewidths=0.7,
        )

    # Place labels with basic collision avoidance: try a ring of candidate
    # offsets around each point and pick the first one that doesn't overlap
    # any already-placed label's bounding box (in data coordinates, using
    # rough font-size-based sizing). Dense clusters (many similar-efficiency
    # bench/rotation players) otherwise produce illegible stacked text.
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    placed_bboxes = []

    candidate_offsets = [
        (6, 4), (6, -10), (-55, 4), (-55, -10),
        (6, 14), (6, -20), (-70, 14), (-70, -20),
        (6, 24), (6, -30), (30, 20), (30, -26),
        (-30, 24), (-30, -30),
    ]

    for _, row in top_efficient.sort_values("points_per_min", ascending=False).iterrows():
        x, y = row["assist_turnover_ratio_capped"], row["points_per_min"]
        placed = False
        for dx, dy in candidate_offsets:
            ann = ax.annotate(
                row["player"], (x, y),
                fontsize=7, color=INK, xytext=(dx, dy), textcoords="offset points",
            )
            bbox = ann.get_window_extent(renderer=renderer)
            overlap = any(bbox.overlaps(pb) for pb in placed_bboxes)
            if not overlap:
                placed_bboxes.append(bbox)
                placed = True
                break
            ann.remove()
        if not placed:
            # fall back to default offset even if it overlaps slightly
            ann = ax.annotate(
                row["player"], (x, y),
                fontsize=7, color=INK, xytext=(6, 4), textcoords="offset points",
            )
            placed_bboxes.append(ann.get_window_extent(renderer=renderer))

    style_ax(ax)
    ax.set_xlabel("Assist / Turnover Ratio (capped at 8)", fontsize=10, color=INK)
    ax.set_ylabel("Points per Minute", fontsize=10, color=INK)
    ax.set_title("Ball Security vs. Scoring Rate - Top 30 Most Efficient Players\ncolored by primary archetype", fontsize=12, color=INK, pad=12)
    ax.legend(loc="lower right", frameon=False, fontsize=8)

    return fig_to_base64(fig)


def chart_win_correlation_heatmap(corr):
    """Heatmap of |pearson_r| for each style/strength metric against win_percentage,
    excluding tautological metrics (net_score, win_score, overall_strength_score)."""
    genuine = corr[~corr["is_tautological"]].copy()
    genuine = genuine.sort_values("pearson_r", key=lambda s: s.abs(), ascending=True)

    fig, ax = plt.subplots(figsize=(7.5, 7.5))

    values = genuine["pearson_r"].values.reshape(-1, 1)
    labels = genuine["metric"].str.replace("_", " ").str.title().tolist()

    im = ax.imshow(values, cmap="RdYlGn", vmin=-1, vmax=1, aspect="auto")

    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=9, color=INK)
    ax.set_xticks([0])
    ax.set_xticklabels(["Correlation with Win %"], fontsize=9, color=INK)

    for i, val in enumerate(genuine["pearson_r"].values):
        text_color = "white" if abs(val) > 0.6 else INK
        ax.text(0, i, f"{val:.2f}", ha="center", va="center", color=text_color, fontsize=9, fontweight="bold")

    for spine in ax.spines.values():
        spine.set_visible(False)

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.15)
    cbar.ax.tick_params(labelsize=8)
    cbar.set_label("Pearson r", fontsize=9, color=INK)

    ax.set_title("What Actually Correlates With Winning\n(n=12 teams, this season only - see caveat in report)", fontsize=11.5, color=INK, pad=14)

    return fig_to_base64(fig)


# Maps team-style-profile-level score columns to the closest matching
# player-archetype-level score column, so a team's identity radar can be
# overlaid against its own roster's average player scores on shared axes.
TEAM_TO_PLAYER_AXIS_MAP = {
    "offense_score": "scoring_archetype_score",
    "defense_score": "defense_archetype_score",
    "shooting_score": "shooting_archetype_score",
    "rebounding_score": "rebounding_archetype_score",
    "assist_rate_score": "playmaking_archetype_score",
    "turnover_control_score": "low_turnover_role_score",
}

AXIS_DISPLAY_LABELS = {
    "offense_score": "Offense",
    "defense_score": "Defense",
    "shooting_score": "Shooting",
    "rebounding_score": "Rebounding",
    "assist_rate_score": "Ball Movement",
    "turnover_control_score": "Turnover Control",
}


def chart_team_identity_radar(style, archetypes, team_name):
    """Radar chart for one team: its own team-level style/strength scores
    (solid) vs. the average of its own roster's matching player-archetype
    scores (dashed), on the same 0-1 scale, so gaps between 'what the team
    profile says' and 'what the current roster's stats actually provide'
    are visible at a glance."""
    team_row = style[style["team_name"] == team_name].iloc[0]

    team_values = [team_row[col] for col in TEAM_TO_PLAYER_AXIS_MAP]

    roster = archetypes[archetypes["team_name"] == team_name]
    player_axis_cols = list(TEAM_TO_PLAYER_AXIS_MAP.values())
    roster_avg = roster[player_axis_cols].mean()
    player_values = [roster_avg[TEAM_TO_PLAYER_AXIS_MAP[col]] for col in TEAM_TO_PLAYER_AXIS_MAP]

    labels = [AXIS_DISPLAY_LABELS[col] for col in TEAM_TO_PLAYER_AXIS_MAP]
    n = len(labels)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    angles += angles[:1]

    team_values += team_values[:1]
    player_values += player_values[:1]

    fig, ax = plt.subplots(figsize=(5, 5), subplot_kw=dict(polar=True))
    ax.set_facecolor(PAPER)

    ax.plot(angles, team_values, color=HARDWOOD, linewidth=2, label="Team Strength Profile")
    ax.fill(angles, team_values, color=HARDWOOD, alpha=0.18)

    ax.plot(angles, player_values, color=COURT_LINE, linewidth=2, linestyle="--", label="Roster Avg (Player Archetype Scores)")
    ax.fill(angles, player_values, color=COURT_LINE, alpha=0.12)

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=9, color=INK)
    ax.set_ylim(0, 1)
    ax.set_yticks([0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0.25", "0.50", "0.75", "1.00"], fontsize=7, color="#7A756A")
    ax.spines["polar"].set_color(LINE)
    ax.grid(color=LINE, linewidth=0.6)

    ax.set_title(team_name, fontsize=13, color=INK, pad=32, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.32), frameon=False, fontsize=8, ncol=1)

    return fig_to_base64(fig)


def main():
    archetypes = pd.read_csv(ARCHETYPES_FILE)
    corr = pd.read_csv(CORR_FILE)
    style = pd.read_csv(STYLE_FILE)

    charts = {}

    print("Building scatter: minutes vs production/min...")
    charts["minutes_vs_production_b64"] = chart_minutes_vs_production(archetypes)

    print("Building scatter: assist/turnover vs points/min...")
    charts["ast_tov_vs_scoring_b64"] = chart_assist_turnover_vs_scoring(archetypes)

    print("Building win-correlation heatmap...")
    charts["win_corr_heatmap_b64"] = chart_win_correlation_heatmap(corr)

    print("Building team identity radar charts (ranks 2, 3, 4)...")
    ranked = style.sort_values("overall_strength_score", ascending=False).reset_index(drop=True)
    radar_teams = ranked.iloc[1:4]["team_name"].tolist()  # ranks 2, 3, 4 (0-indexed 1:4)

    for team_name in radar_teams:
        key = f"radar_{team_name.lower().replace(' ', '_')}_b64"
        charts[key] = chart_team_identity_radar(style, archetypes, team_name)

    charts["_radar_team_order"] = radar_teams

    return charts


if __name__ == "__main__":
    result = main()
    print("\nCharts generated:")
    for k in result:
        if k != "_radar_team_order":
            print(f"  {k} ({len(result[k])} chars base64)")
    print("\nRadar team order:", result["_radar_team_order"])
