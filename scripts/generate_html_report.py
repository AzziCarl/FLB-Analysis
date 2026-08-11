"""
Generates a styled HTML version of the FLB analysis report, meant to actually
be read by a coaching staff (as opposed to flb_analysis_report_2025_2026.txt,
which is a plain-text dump of the same underlying data).

Run this AFTER generate_analysis_report.py (or independently - it reads the
same processed CSVs directly, it doesn't depend on the .txt report).
"""

from datetime import datetime
from pathlib import Path
import html as html_lib

import pandas as pd

from build_charts import main as build_charts


PROCESSED_DIR = Path("data/processed")
REPORT_DIR = Path("reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

STANDINGS_FILE = PROCESSED_DIR / "standings_2025_2026.csv"
POWER_FILE = PROCESSED_DIR / "team_power_rankings_2025_2026.csv"
PLAYERS_FILE = PROCESSED_DIR / "player_rankings_2025_2026.csv"
EFFICIENCY_FILE = PROCESSED_DIR / "player_efficiency_rankings_2025_2026.csv"
STRENGTHS_FILE = PROCESSED_DIR / "team_strengths_2025_2026.csv"
STYLE_FILE = PROCESSED_DIR / "team_style_profiles_2025_2026.csv"
HOME_AWAY_FILE = PROCESSED_DIR / "home_away_analysis_2025_2026.csv"
MATCHUP_FILE = PROCESSED_DIR / "matchup_summary_2025_2026.csv"
FIT_FILE = PROCESSED_DIR / "player_team_fit_scores_2025_2026.csv"
PLAYER_ARCHETYPES_FILE = PROCESSED_DIR / "player_archetypes_2025_2026.csv"

# Heuristic list of players identified as import/foreign roster spots, used to
# build the "Lebanese Players" section below. This is a manually-reviewed
# name-based heuristic (NOT sourced from an official nationality field, since
# none exists in the RealGM data) - confirmed/corrected by hand against the
# 2025-2026 roster (e.g. Hayk Gyokchyan and Miguel Martinez are Lebanese
# despite non-Arabic names; both are excluded from this list on purpose).
LIKELY_IMPORT_PLAYERS = [
    "Kenny Wooten", "Paris Bass", "Anyeuri Alberto Castillo Correa", "Maurice Kemp",
    "Khalid Thomas", "Tyler Bey", "Daniel Hamilton", "Desi Washington", "Christian Brown",
    "Perrin Buford", "Majur Majak", "A.J. English III", "Jordan Stevens",
    "Jeremiah Gambrell, Jr.", "Trazarien White", "Clint Chapman", "Anthony Fairley",
    "Sam Daniel", "Ricky Ledo", "Makye Richard", "Nuni Omot", "Donte McGill",
    "Amari Kelly", "Javion Blake", "Kevin Murphy", "Tray Jackson", "Kedrian Johnson",
    "Glenn Cosey", "Walter Hodge", "Petar Rakicevic",
]
SEASON_STATS_FILE = PROCESSED_DIR / "player_season_stats_2025_2026.csv"

OUTPUT_FILE = REPORT_DIR / "flb_analysis_report_2025_2026.html"


def esc(value):
    return html_lib.escape(str(value))


def slugify(team_name):
    return "".join(ch if ch.isalnum() else "-" for ch in team_name.lower()).strip("-")


def fmt(value, decimals=None):
    if pd.isna(value):
        return "-"
    if decimals is not None:
        return f"{value:.{decimals}f}"
    return str(value)


def table_html(df, columns, headers=None, rank_col=None, css_class="stat-table"):
    headers = headers or columns
    rows = []
    for _, row in df.iterrows():
        cells = []
        for col in columns:
            val = row[col]
            is_numeric = isinstance(val, (int, float)) and not isinstance(val, bool)
            cell_class = "num" if is_numeric else ""
            if col == rank_col:
                cell_class += " rank"
            cells.append(f'<td class="{cell_class.strip()}">{esc(fmt(val, 2) if isinstance(val, float) else fmt(val))}</td>')
        rows.append(f"<tr>{''.join(cells)}</tr>")

    header_html = "".join(f"<th>{esc(h)}</th>" for h in headers)
    return f"""
    <div class="table-scroll">
    <table class="{css_class}">
      <thead><tr>{header_html}</tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
    </div>
    """


def badge(text, kind="need"):
    return f'<span class="badge badge-{kind}">{esc(text)}</span>'


def build_team_identity_cards(style_df):
    cards = []
    for _, row in style_df.iterrows():
        needs = [row["team_need_1"], row["team_need_2"], row["team_need_3"]]
        seen = []
        for n in needs:
            if n not in seen:
                seen.append(n)
        need_badges = "".join(badge(n, "need") for n in seen)

        cards.append(f"""
        <div class="team-card" id="team-{esc(slugify(row['team_name']))}">
          <div class="team-card-header">
            <span class="team-name">{esc(row['team_name'])}</span>
            <span class="team-record">{int(row['wins'])}-{int(row['losses'])}</span>
          </div>
          <div class="team-tags">
            {badge(row['system_type'], 'system')}
            {badge(row['pace_label'], 'style')}
            {badge(row['shot_profile_label'], 'style')}
            {badge(row['defensive_identity_label'], 'style')}
          </div>
          <div class="team-needs-label">Top needs</div>
          <div class="team-tags">{need_badges}</div>
        </div>
        """)
    return "\n".join(cards)


def build_fit_cards(fit_df, style_df):
    cards = []
    team_order = style_df["team_name"].tolist()

    for team in team_order:
        team_rows = fit_df[fit_df["target_team"] == team]

        marquee = team_rows[(~team_rows["is_current_team"])].sort_values(
            "need_fit_score", ascending=False
        ).head(3)

        hidden = team_rows[team_rows["hidden_gem_rank"] <= 3].sort_values("hidden_gem_rank").head(3)

        underused = team_rows[
            (team_rows["is_current_team"]) & (team_rows["underused_signal"].notna())
        ].drop_duplicates(subset=["player"])

        def player_row_html(row, show_current_team=True):
            sub = f'<span class="fit-subtext">from {esc(row["player_current_team"])}</span>' if show_current_team else ""
            return f"""
            <li class="fit-row">
              <div class="fit-row-top">
                <span class="fit-player-group">
                  <span class="fit-player">{esc(row['player'])}</span>
                  {sub}
                </span>
                <span class="fit-score">{fmt(row['need_fit_score'], 1)}</span>
              </div>
              <div class="fit-reason">{esc(row['fit_reason'])}</div>
            </li>
            """

        marquee_html = "".join(player_row_html(r) for _, r in marquee.iterrows()) or '<li class="fit-empty">No qualifying candidates found.</li>'
        hidden_html = "".join(player_row_html(r) for _, r in hidden.iterrows()) or '<li class="fit-empty">No under-the-radar candidates surfaced for this team\'s current needs.</li>'

        if underused.empty:
            underused_html = '<p class="fit-empty">No underused-player signal on this roster right now.</p>'
        else:
            items = []
            for _, r in underused.iterrows():
                items.append(f"""
                <li class="fit-row">
                  <div class="fit-row-top">
                    <span class="fit-player-group">
                      <span class="fit-player">{esc(r['player'])}</span>
                      <span class="fit-subtext">{fmt(r['avg_minutes'],1)} min/g &middot; {esc(r['minutes_role'])}</span>
                    </span>
                    <span class="fit-score">{fmt(r['need_fit_score'], 1)}</span>
                  </div>
                  <div class="fit-reason">{esc(r['fit_reason'])}</div>
                </li>
                """)
            underused_html = f'<ul class="fit-list">{"".join(items)}</ul>'

        cards.append(f"""
        <div class="fit-card" id="fit-{esc(slugify(team))}">
          <h3 class="fit-card-title">{esc(team)}</h3>

          <div class="fit-block">
            <div class="fit-block-label">Best statistical fits (any player)</div>
            <ul class="fit-list">{marquee_html}</ul>
          </div>

          <div class="fit-block">
            <div class="fit-block-label">Hidden-gem fits <span class="fit-block-note">(excludes current roster + league's most prominent players)</span></div>
            <ul class="fit-list">{hidden_html}</ul>
          </div>

          <div class="fit-block">
            <div class="fit-block-label">Possible underused players on this roster</div>
            {underused_html}
          </div>
        </div>
        """)

    return "\n".join(cards)


def main():
    standings = pd.read_csv(STANDINGS_FILE)
    power = pd.read_csv(POWER_FILE)
    players = pd.read_csv(PLAYERS_FILE)
    efficiency = pd.read_csv(EFFICIENCY_FILE)
    strengths = pd.read_csv(STRENGTHS_FILE)
    style = pd.read_csv(STYLE_FILE)
    home_away = pd.read_csv(HOME_AWAY_FILE)
    matchup = pd.read_csv(MATCHUP_FILE)
    fit = pd.read_csv(FIT_FILE)
    archetypes = pd.read_csv(PLAYER_ARCHETYPES_FILE)
    season_stats = pd.read_csv(SEASON_STATS_FILE)

    generated_at = datetime.now().strftime("%B %d, %Y")
    leader = standings.iloc[0]

    missing_from_season_stats = len(set(archetypes["player"]) - set(season_stats["player"]))

    team_options = "".join(
        f'<option value="{esc(slugify(t))}">{esc(t)}</option>' for t in style["team_name"]
    )

    standings_table = table_html(
        standings,
        ["rank", "team", "wins", "losses", "win_percentage", "points_for_per_game", "points_against_per_game", "point_difference_per_game"],
        ["Rk", "Team", "W", "L", "Win%", "PF/g", "PA/g", "Diff/g"],
        rank_col="rank",
    )

    power_table = table_html(
        power,
        ["power_rank", "team_name", "power_score", "wins", "losses", "point_difference_per_game"],
        ["Rk", "Team", "Power", "W", "L", "Diff/g"],
        rank_col="power_rank",
    )

    strengths_table = table_html(
        strengths,
        ["strength_rank", "team_name", "overall_league_tier", "offense_league_tier", "defense_league_tier", "points_for_per_game", "points_against_per_game"],
        ["Rk", "Team", "Overall", "Offense", "Defense", "PF/g", "PA/g"],
        rank_col="strength_rank",
    )

    players_table = table_html(
        players.head(20),
        ["player_rank", "player", "team_name", "player_score", "gp", "mpg", "ppg", "rpg", "apg"],
        ["Rk", "Player", "Team", "Score", "GP", "MPG", "PPG", "RPG", "APG"],
        rank_col="player_rank",
    )

    efficiency_table = table_html(
        efficiency.head(20),
        ["efficiency_rank", "player", "team_name", "efficiency_score", "production_per_minute", "ppg", "rpg", "apg"],
        ["Rk", "Player", "Team", "Efficiency", "Prod/min", "PPG", "RPG", "APG"],
        rank_col="efficiency_rank",
    )

    lebanese_players = players[~players["player"].isin(LIKELY_IMPORT_PLAYERS)].copy()
    lebanese_players = lebanese_players.sort_values("player_score", ascending=False).reset_index(drop=True)
    lebanese_players.insert(0, "lebanese_power_rank", lebanese_players.index + 1)
    lebanese_power_table = table_html(
        lebanese_players.head(15),
        ["lebanese_power_rank", "player", "team_name", "player_score", "gp", "mpg", "ppg", "rpg", "apg"],
        ["Rk", "Player", "Team", "Score", "GP", "MPG", "PPG", "RPG", "APG"],
        rank_col="lebanese_power_rank",
    )

    lebanese_efficiency = efficiency[~efficiency["player"].isin(LIKELY_IMPORT_PLAYERS)].copy()
    lebanese_efficiency = lebanese_efficiency.sort_values("efficiency_score", ascending=False).reset_index(drop=True)
    lebanese_efficiency.insert(0, "lebanese_efficiency_rank", lebanese_efficiency.index + 1)
    lebanese_efficiency_table = table_html(
        lebanese_efficiency,
        ["lebanese_efficiency_rank", "player", "team_name", "efficiency_score", "production_per_minute", "ppg", "rpg", "apg"],
        ["Rk", "Player", "Team", "Efficiency", "Prod/min", "PPG", "RPG", "APG"],
        rank_col="lebanese_efficiency_rank",
    )

    home_away_table = table_html(
        home_away,
        ["home_away_rank", "team", "home_win_percentage", "away_win_percentage", "home_advantage_score"],
        ["Rk", "Team", "Home Win%", "Away Win%", "Home Adv."],
        rank_col="home_away_rank",
    )

    matchup_sorted = matchup.sort_values(by=["win_percentage", "point_difference_per_game"], ascending=[False, False]).head(20)
    matchup_table = table_html(
        matchup_sorted,
        ["team", "opponent", "games_played", "wins", "losses", "win_percentage", "point_difference_per_game"],
        ["Team", "Opponent", "GP", "W", "L", "Win%", "Diff/g"],
    )

    team_cards_html = build_team_identity_cards(style)
    fit_cards_html = build_fit_cards(fit, style)

    print("Generating charts...")
    charts = build_charts()
    radar_team_order = charts["_radar_team_order"]

    radar_cards_html = ""
    for team_name in radar_team_order:
        key = f"radar_{team_name.lower().replace(' ', '_')}_b64"
        radar_cards_html += f"""
        <div class="chart-card">
          <img src="data:image/png;base64,{charts[key]}" alt="Team identity radar for {esc(team_name)}" style="width:100%;height:auto;">
        </div>
        """

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FLB Analysis Report 2025-2026</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Libre+Franklin:wght@400;500;600;700;800&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root {{
    --ink: #1B1F23;
    --paper: #EAE6DA;
    --paper-raised: #F3F0E7;
    --hardwood: #C1571B;
    --amber: #E8A33D;
    --court-line: #2F4858;
    --chalk: #F7F5EF;
    --line: #D2CBBA;
    --good: #3D7A4F;
    --bad: #A63A3A;
  }}

  * {{ box-sizing: border-box; }}

  html, body {{
    overflow-x: hidden;
  }}

  body {{
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font-family: 'Libre Franklin', sans-serif;
    font-size: 15px;
    line-height: 1.5;
  }}

  .wrap {{
    max-width: 1180px;
    margin: 0 auto;
    padding: 0 24px 80px;
  }}

  /* ---------- Header / scoreboard hero ---------- */
  .hero {{
    background: var(--ink);
    color: var(--chalk);
    padding: 48px 24px 36px;
    margin-bottom: 40px;
  }}
  .hero-inner {{
    max-width: 1180px;
    margin: 0 auto;
  }}
  .hero-eyebrow {{
    font-family: 'IBM Plex Mono', monospace;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--amber);
    font-size: 12px;
    margin-bottom: 10px;
  }}
  .hero-title {{
    font-family: 'Bebas Neue', sans-serif;
    font-size: 56px;
    letter-spacing: 0.02em;
    line-height: 1;
    margin: 0 0 6px;
  }}
  .hero-sub {{
    color: #C7C2B8;
    font-size: 15px;
    margin-bottom: 28px;
  }}
  .scoreboard {{
    display: flex;
    gap: 28px;
    flex-wrap: wrap;
    border-top: 1px solid #3A3F45;
    padding-top: 20px;
  }}
  .scoreboard-item {{
    min-width: 130px;
  }}
  .scoreboard-label {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #9A968C;
    margin-bottom: 4px;
  }}
  .scoreboard-value {{
    font-family: 'Bebas Neue', sans-serif;
    font-size: 30px;
    color: var(--amber);
    letter-spacing: 0.01em;
  }}

  /* ---------- Section chrome ---------- */
  section {{
    margin-bottom: 52px;
  }}
  .section-header {{
    display: flex;
    align-items: baseline;
    gap: 14px;
    border-bottom: 3px solid var(--ink);
    padding-bottom: 8px;
    margin-bottom: 18px;
  }}
  .section-title {{
    font-family: 'Bebas Neue', sans-serif;
    font-size: 28px;
    letter-spacing: 0.03em;
    color: var(--ink);
  }}
  .section-note {{
    font-size: 13px;
    color: #5C574C;
    margin: 0 0 16px;
  }}

  /* ---------- Tables ---------- */
  .table-scroll {{
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
    max-width: 100%;
  }}
  table.stat-table {{
    width: 100%;
    min-width: 560px;
    border-collapse: collapse;
    background: var(--paper-raised);
    font-size: 13.5px;
  }}
  table.stat-table th {{
    font-family: 'IBM Plex Mono', monospace;
    text-transform: uppercase;
    font-size: 11px;
    letter-spacing: 0.05em;
    text-align: left;
    color: var(--chalk);
    background: var(--court-line);
    padding: 9px 10px;
  }}
  table.stat-table td {{
    padding: 8px 10px;
    border-bottom: 1px solid var(--line);
  }}
  table.stat-table tr:nth-child(even) td {{
    background: #E4E0D3;
  }}
  table.stat-table td.num {{
    font-family: 'IBM Plex Mono', monospace;
    text-align: right;
  }}
  table.stat-table td.rank {{
    font-family: 'IBM Plex Mono', monospace;
    font-weight: 600;
    color: var(--hardwood);
    text-align: center;
  }}

  /* ---------- Team identity cards ---------- */
  .team-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
    gap: 14px;
  }}
  .team-card {{
    background: var(--paper-raised);
    border: 1px solid var(--line);
    border-left: 5px solid var(--hardwood);
    padding: 14px 16px;
  }}
  .team-card-header {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-bottom: 10px;
  }}
  .team-name {{
    font-weight: 700;
    font-size: 15px;
  }}
  .team-record {{
    font-family: 'IBM Plex Mono', monospace;
    color: var(--hardwood);
    font-weight: 600;
  }}
  .team-tags {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 10px;
  }}
  .team-needs-label {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #7A756A;
    margin-bottom: 6px;
  }}
  .badge {{
    display: inline-block;
    font-size: 11px;
    padding: 3px 9px;
    border-radius: 2px;
    font-family: 'IBM Plex Mono', monospace;
  }}
  .badge-system {{ background: var(--court-line); color: var(--chalk); }}
  .badge-style {{ background: #DCD5C2; color: var(--ink); }}
  .badge-need {{ background: var(--hardwood); color: var(--chalk); }}

  /* ---------- Fit cards ---------- */
  .team-jump {{
    margin-bottom: 20px;
  }}
  .team-jump select {{
    font-family: 'Libre Franklin', sans-serif;
    font-size: 14px;
    padding: 8px 12px;
    border: 2px solid var(--ink);
    background: var(--paper-raised);
    color: var(--ink);
  }}

  .fit-card {{
    background: var(--paper-raised);
    border: 1px solid var(--line);
    padding: 20px 22px;
    margin-bottom: 18px;
  }}
  .fit-card-title {{
    font-family: 'Bebas Neue', sans-serif;
    font-size: 24px;
    letter-spacing: 0.02em;
    margin: 0 0 14px;
    color: var(--hardwood);
  }}
  .fit-block {{
    margin-bottom: 14px;
  }}
  .fit-block:last-child {{ margin-bottom: 0; }}
  .fit-block-label {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--court-line);
    margin-bottom: 6px;
    border-bottom: 1px solid var(--line);
    padding-bottom: 4px;
  }}
  .fit-block-note {{
    text-transform: none;
    letter-spacing: normal;
    color: #7A756A;
    font-size: 10.5px;
  }}
  .fit-list {{
    list-style: none;
    margin: 0;
    padding: 0;
  }}
  .fit-row {{
    display: flex;
    flex-direction: column;
    gap: 3px;
    padding: 7px 0;
    border-bottom: 1px dashed var(--line);
  }}
  .fit-row:last-child {{ border-bottom: none; }}
  .fit-row-top {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
  }}
  .fit-player-group {{
    display: flex;
    align-items: baseline;
    gap: 8px;
    min-width: 0;
    flex: 1 1 auto;
  }}
  .fit-player {{
    font-weight: 600;
    white-space: nowrap;
  }}
  .fit-subtext {{
    font-size: 11px;
    color: #7A756A;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    min-width: 0;
  }}
  .fit-score {{
    grid-area: score;
    font-family: 'IBM Plex Mono', monospace;
    font-weight: 600;
    color: var(--hardwood);
    white-space: nowrap;
    flex: 0 0 auto;
  }}
  .fit-reason {{
    font-size: 12px;
    color: #5C574C;
  }}
  .fit-empty {{
    font-size: 13px;
    color: #7A756A;
    font-style: italic;
  }}

  /* ---------- Charts ---------- */
  .chart-block {{
    background: var(--paper-raised);
    border: 1px solid var(--line);
    padding: 16px;
    margin-bottom: 18px;
  }}
  .chart-block img {{
    width: 100%;
    height: auto;
    display: block;
  }}
  .chart-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
    gap: 16px;
  }}
  .chart-card {{
    background: var(--paper-raised);
    border: 1px solid var(--line);
    padding: 12px;
  }}

  /* ---------- Notes / caveats ---------- */
  .note-box {{
    background: #DED2BE;
    border-left: 5px solid var(--amber);
    padding: 14px 18px;
    font-size: 13px;
    margin-bottom: 20px;
  }}
  .note-box strong {{ color: var(--hardwood); }}

  footer {{
    border-top: 3px solid var(--ink);
    padding-top: 16px;
    font-size: 12px;
    color: #7A756A;
    font-family: 'IBM Plex Mono', monospace;
  }}

  @media print {{
    .hero {{ background: none !important; color: var(--ink) !important; }}
    .hero-eyebrow, .scoreboard-value {{ color: var(--ink) !important; }}
    section {{ break-inside: avoid; }}
  }}
</style>
</head>
<body>

<div class="hero">
  <div class="hero-inner">
    <div class="hero-eyebrow">Lebanese Division A &middot; 2025-2026 Season</div>
    <div class="hero-title">FLB Analysis Report</div>
    <div class="hero-sub">Generated {esc(generated_at)} &middot; RealGM-sourced data, {len(archetypes)} players tracked across {len(style)} teams</div>
    <div class="scoreboard">
      <div class="scoreboard-item">
        <div class="scoreboard-label">League Leader</div>
        <div class="scoreboard-value">{esc(leader['team'])}</div>
      </div>
      <div class="scoreboard-item">
        <div class="scoreboard-label">Record</div>
        <div class="scoreboard-value">{int(leader['wins'])}-{int(leader['losses'])}</div>
      </div>
      <div class="scoreboard-item">
        <div class="scoreboard-label">Point Diff/g</div>
        <div class="scoreboard-value">+{fmt(leader['point_difference_per_game'],1)}</div>
      </div>
      <div class="scoreboard-item">
        <div class="scoreboard-label">Teams Tracked</div>
        <div class="scoreboard-value">{len(style)}</div>
      </div>
    </div>
  </div>
</div>

<div class="wrap">

  <div class="note-box">
    <strong>How to read the scores in this report:</strong> All "score" and "tier" fields (offense_score, overall_league_tier, need_fit_score, etc.) are normalized RELATIVE TO THIS SEASON'S FIELD ONLY. A team or player labeled "Elite" is top of this season's field, not an absolute historical benchmark, and these values should not be compared across different seasons.
  </div>

  <div class="note-box">
    <strong>Data-quality note:</strong> {missing_from_season_stats} of {len(archetypes)} players appear in box-score data but are missing from the RealGM season-stats scrape (player_season_stats_2025_2026.csv). Player rankings and efficiency rankings below are built from that season-stats file and may be missing some real players as a result. The Player-Team Fit section uses the more complete box-score-derived archetypes file instead.
  </div>

  <section>
    <div class="section-header"><span class="section-title">Standings</span></div>
    {standings_table}
  </section>

  <section>
    <div class="section-header"><span class="section-title">Team Power Rankings</span></div>
    {power_table}
  </section>

  <section>
    <div class="section-header"><span class="section-title">Team Strengths</span></div>
    {strengths_table}
  </section>

  <section>
    <div class="section-header"><span class="section-title">What Actually Correlates With Winning</span></div>
    <p class="section-note">Pearson correlation between each normalized style/strength metric and win percentage, across this season's 12 teams. Excludes tautological metrics (net score, win score, overall strength score) that are mechanically tied to winning. <strong>Caveat:</strong> n=12 is a small, noisy sample - read these as hypotheses worth re-checking next season, not proven fact.</p>
    <div class="chart-block">
      <img src="data:image/png;base64,{charts['win_corr_heatmap_b64']}" alt="Heatmap of correlation between team metrics and win percentage">
    </div>
  </section>

  <section>
    <div class="section-header"><span class="section-title">Team Identities &amp; Needs</span></div>
    <p class="section-note">Playing style, system identity, and the top statistical needs feeding the Player-Team Fit section below.</p>
    <div class="team-grid">
      {team_cards_html}
    </div>
  </section>

  <section>
    <div class="section-header"><span class="section-title">Team Profile vs. Roster: Ranks #2-#4</span></div>
    <p class="section-note">For each of this season's #2, #3, and #4 ranked teams: the solid line is the team's own normalized strength profile (offense, defense, shooting, rebounding, ball movement, turnover control). The dashed line is the average of that team's <em>own current roster's</em> matching player-archetype scores. A gap between the two lines suggests the team's on-paper identity isn't fully backed by the individual stat profiles of the players actually on the roster.</p>
    <div class="chart-grid">
      {radar_cards_html}
    </div>
  </section>

  <section>
    <div class="section-header"><span class="section-title">Top Player Rankings</span></div>
    {players_table}
  </section>

  <section>
    <div class="section-header"><span class="section-title">Top Player Efficiency Rankings</span></div>
    {efficiency_table}
  </section>

  <section>
    <div class="section-header"><span class="section-title">Lebanese Players</span></div>
    <p class="section-note">Import/foreign roster spots removed via manual name review (RealGM data has no nationality field, so this is a hand-checked heuristic, not an official list). Report any misclassified players so the list can be corrected.</p>
    <h3 style="font-family:'IBM Plex Mono',monospace;font-size:13px;text-transform:uppercase;letter-spacing:0.05em;color:var(--court-line);margin:0 0 10px;">Power Ranking (Top 15)</h3>
    {lebanese_power_table}
    <h3 style="font-family:'IBM Plex Mono',monospace;font-size:13px;text-transform:uppercase;letter-spacing:0.05em;color:var(--court-line);margin:22px 0 10px;">Efficiency Rankings (Full List)</h3>
    {lebanese_efficiency_table}
  </section>

  <section>
    <div class="section-header"><span class="section-title">Player Shape: Usage &amp; Ball Security</span></div>
    <p class="section-note">Two views into individual player profiles, built from box-score-derived archetype scores (all 199 tracked players, not just the season-stats subset).</p>
    <div class="chart-block">
      <img src="data:image/png;base64,{charts['minutes_vs_production_b64']}" alt="Scatter plot of minutes per game vs production per minute">
    </div>
    <div class="chart-block">
      <img src="data:image/png;base64,{charts['ast_tov_vs_scoring_b64']}" alt="Scatter plot of assist to turnover ratio vs points per minute, colored by archetype">
    </div>
  </section>

  <section>
    <div class="section-header"><span class="section-title">Home / Away Analysis</span></div>
    {home_away_table}
  </section>

  <section>
    <div class="section-header"><span class="section-title">Best Matchup Records</span></div>
    {matchup_table}
  </section>

  <section id="fit-section">
    <div class="section-header"><span class="section-title">Player-Team Fit</span></div>
    <p class="section-note">Statistical fit against each team's current needs. "Best statistical fits" includes elite/prominent players; "Hidden-gem fits" excludes them to surface genuine under-the-radar value. This is a shortlist starting point based on statistical archetype match - not a scouting, medical, or character evaluation.</p>
    <div class="team-jump">
      <label for="team-jump-select">Jump to team: </label>
      <select id="team-jump-select" onchange="if(this.value){{document.getElementById('fit-'+this.value).scrollIntoView({{behavior:'smooth'}});}}">
        <option value="">Select a team&hellip;</option>
        {team_options}
      </select>
    </div>
    {fit_cards_html}
  </section>

  <footer>
    Report generated by generate_html_report.py &middot; FLB Analysis Pipeline &middot; {esc(generated_at)}
  </footer>

</div>

</body>
</html>
"""

    OUTPUT_FILE.write_text(html_doc, encoding="utf-8")

    print("\nHTML report saved:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()
