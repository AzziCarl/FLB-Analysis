import re
import time
from io import StringIO
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


RAW_DIR = Path("data/raw/realgm")
PROCESSED_DIR = Path("data/processed")
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

SEASON = "2025-2026"
LEAGUE = "Lebanese Division A"
YEAR = "2026"

BASE_URL = "https://basketball.realgm.com"
TEAMS_URL = "https://basketball.realgm.com/international/league/95/Lebanese-Division-A/teams"

RAW_LINKS_OUTPUT = RAW_DIR / "realgm_boxscore_links_2025_2026.csv"
RAW_TABLES_OUTPUT = RAW_DIR / "realgm_boxscore_tables_raw_2025_2026.csv"
PROCESSED_OUTPUT = PROCESSED_DIR / "player_game_boxscores_2025_2026.csv"


def clean_columns(df):
    df = df.copy()

    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
        .str.replace("#", "rank", regex=False)
        .str.replace("%", "_pct", regex=False)
        .str.replace("3p", "three_p", regex=False)
        .str.replace("2p", "two_p", regex=False)
        .str.replace("+/-", "plus_minus", regex=False)
        .str.replace("/", "_per_", regex=False)
        .str.replace("-", "_", regex=False)
        .str.replace(" ", "_", regex=False)
        .str.replace(".", "", regex=False)
    )

    return df


def get_html_with_browser(url):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=50)

        page = browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 768},
        )

        try:
            page.route(
                "**/*",
                lambda route: route.abort()
                if route.request.resource_type in ["image", "font", "media"]
                else route.continue_(),
            )
        except Exception:
            pass

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
        except PlaywrightTimeoutError:
            print(f"Timeout loading page, continuing: {url}")

        time.sleep(3)

        html = page.content()
        browser.close()

        return html


def get_team_schedule_links():
    print("Getting team schedule links...")

    html = get_html_with_browser(TEAMS_URL)

    links = re.findall(r'href="([^"]*?/team/\d+/[^"]*?/schedule(?:/\d+)?)"', html)

    full_links = []

    for link in links:
        full_url = urljoin(BASE_URL, link)

        if not full_url.endswith(f"/schedule/{YEAR}"):
            full_url = re.sub(r"/schedule(?:/\d+)?$", f"/schedule/{YEAR}", full_url)

        full_links.append(full_url)

    full_links = sorted(set(full_links))

    if len(full_links) == 0:
        raise Exception("No team schedule links found.")

    print(f"Found {len(full_links)} team schedule links.")

    return full_links


def extract_boxscore_links_from_schedule(schedule_url):
    html = get_html_with_browser(schedule_url)

    links = re.findall(r'href="([^"]*?/international/boxscore/[^"]+)"', html)

    full_links = []

    for link in links:
        full_url = urljoin(BASE_URL, link)
        full_links.append(full_url)

    return sorted(set(full_links))


def collect_all_boxscore_links():
    schedule_links = get_team_schedule_links()

    all_boxscore_links = []

    for schedule_url in schedule_links:
        print(f"Checking schedule page: {schedule_url}")

        links = extract_boxscore_links_from_schedule(schedule_url)

        print(f"Found {len(links)} boxscore links.")

        for link in links:
            all_boxscore_links.append(
                {
                    "boxscore_url": link,
                    "schedule_source": schedule_url,
                }
            )

        time.sleep(2)

    links_df = pd.DataFrame(all_boxscore_links)

    if links_df.empty:
        raise Exception("No boxscore links found.")

    links_df = links_df.drop_duplicates(subset=["boxscore_url"]).reset_index(drop=True)
    links_df.to_csv(RAW_LINKS_OUTPUT, index=False, encoding="utf-8-sig")

    print("\nUnique boxscore links:")
    print(len(links_df))
    print(f"Saved: {RAW_LINKS_OUTPUT}")

    return links_df["boxscore_url"].tolist()


def parse_boxscore_url(url):
    parts = url.rstrip("/").split("/")

    game_id = parts[-1]
    matchup_slug = parts[-2]
    date = parts[-3]

    if "-at-" in matchup_slug:
        away_slug, home_slug = matchup_slug.split("-at-", 1)
    else:
        away_slug = None
        home_slug = None

    away_team = away_slug.replace("-", " ") if away_slug else None
    home_team = home_slug.replace("-", " ") if home_slug else None

    return {
        "game_id": game_id,
        "game_date": date,
        "matchup_slug": matchup_slug,
        "away_team_from_url": away_team,
        "home_team_from_url": home_team,
    }


def looks_like_player_table(df):
    cols = [str(c).lower().strip() for c in df.columns]

    has_player = any(c in ["player", "players"] or "player" in c for c in cols)

    stat_words = [
        "min",
        "fgm",
        "fga",
        "three_pm",
        "three_pa",
        "ftm",
        "fta",
        "orb",
        "drb",
        "reb",
        "trb",
        "ast",
        "stl",
        "blk",
        "tov",
        "pf",
        "pts",
    ]

    stat_hits = sum(any(word in c for c in cols) for word in stat_words)

    return has_player and stat_hits >= 5 and df.shape[0] >= 3


def standardize_boxscore_columns(df):
    df = clean_columns(df)

    rename_map = {
        "min": "minutes",
        "mins": "minutes",
        "reb": "rpg_total",
        "trb": "rebounds",
        "tot": "rebounds",
        "ast": "assists",
        "stl": "steals",
        "blk": "blocks",
        "to": "turnovers",
        "tov": "turnovers",
        "pf": "fouls",
        "pts": "points",
    }

    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

    return df


def scrape_one_boxscore(url):
    meta = parse_boxscore_url(url)

    print(f"Scraping boxscore: {meta['game_date']} | {meta['matchup_slug']}")

    html = get_html_with_browser(url)

    try:
        tables = pd.read_html(StringIO(html))
    except ValueError:
        print("No tables found.")
        return pd.DataFrame(), pd.DataFrame()

    raw_tables = []

    for i, table in enumerate(tables):
        table_copy = table.copy()
        table_copy["source"] = url
        table_copy["table_index"] = i
        table_copy["game_id"] = meta["game_id"]
        table_copy["game_date"] = meta["game_date"]
        table_copy["matchup_slug"] = meta["matchup_slug"]
        raw_tables.append(table_copy)

    player_tables = []

    for i, table in enumerate(tables):
        if looks_like_player_table(table):
            clean_table = standardize_boxscore_columns(table)

            clean_table["boxscore_table_order"] = len(player_tables) + 1
            clean_table["source"] = url

            for key, value in meta.items():
                clean_table[key] = value

            player_tables.append(clean_table)

    if len(player_tables) == 0:
        print("No player tables detected.")
        raw_df = pd.concat(raw_tables, ignore_index=True) if raw_tables else pd.DataFrame()
        return raw_df, pd.DataFrame()

    away_team = meta["away_team_from_url"]
    home_team = meta["home_team_from_url"]

    for idx, table in enumerate(player_tables):
        if idx == 0:
            table["team_from_url"] = away_team
            table["opponent_from_url"] = home_team
            table["home_away"] = "away"
        elif idx == 1:
            table["team_from_url"] = home_team
            table["opponent_from_url"] = away_team
            table["home_away"] = "home"
        else:
            table["team_from_url"] = None
            table["opponent_from_url"] = None
            table["home_away"] = None

    raw_df = pd.concat(raw_tables, ignore_index=True) if raw_tables else pd.DataFrame()
    players_df = pd.concat(player_tables, ignore_index=True)

    return raw_df, players_df


def clean_player_rows(df):
    df = df.copy()

    if "player" not in df.columns:
        possible_player_cols = [col for col in df.columns if "player" in str(col).lower()]
        if possible_player_cols:
            df = df.rename(columns={possible_player_cols[0]: "player"})

    if "player" in df.columns:
        df = df[df["player"].notna()].copy()
        df["player"] = df["player"].astype(str).str.strip()

        bad_players = [
            "",
            "team totals",
            "totals",
            "total",
            "starters",
            "bench",
        ]

        df = df[~df["player"].str.lower().isin(bad_players)].copy()

    return df


def convert_numeric_columns(df):
    """
    Converts columns to numeric where possible, leaving genuinely non-numeric
    (text) columns untouched.

    NOTE: pd.to_numeric(..., errors="ignore") used to do this, but that
    parameter is deprecated (and removed in newer pandas versions) - it will
    raise or behave unexpectedly on a pandas upgrade. This does the same job
    explicitly: try converting with errors="coerce", and only keep the
    converted version if doing so didn't silently turn any real (originally
    non-null) value into NaN. If it did, the column wasn't actually fully
    numeric, so the original text values are kept as-is.
    """
    df = df.copy()

    skip_cols = [
        "season",
        "league",
        "game_id",
        "game_date",
        "matchup_slug",
        "player",
        "team_from_url",
        "opponent_from_url",
        "home_away",
        "source",
    ]

    for col in df.columns:
        if col in skip_cols:
            continue

        original = df[col]
        coerced = pd.to_numeric(original, errors="coerce")

        newly_nulled = coerced.isna() & original.notna()

        if not newly_nulled.any():
            df[col] = coerced
        # else: leave the original column untouched - it has real non-numeric values

    return df


def main():
    boxscore_links = collect_all_boxscore_links()

    all_raw_tables = []
    all_player_tables = []

    for i, url in enumerate(boxscore_links, start=1):
        print(f"\n{i}/{len(boxscore_links)}")

        raw_df, players_df = scrape_one_boxscore(url)

        if not raw_df.empty:
            all_raw_tables.append(raw_df)

        if not players_df.empty:
            all_player_tables.append(players_df)

        time.sleep(2)

    if len(all_raw_tables) > 0:
        raw_tables = pd.concat(all_raw_tables, ignore_index=True)
        raw_tables.to_csv(RAW_TABLES_OUTPUT, index=False, encoding="utf-8-sig")
        print(f"\nSaved raw boxscore tables: {RAW_TABLES_OUTPUT}")
        print(raw_tables.shape)

    if len(all_player_tables) == 0:
        raise Exception("No player boxscore tables were scraped.")

    boxscores = pd.concat(all_player_tables, ignore_index=True)

    boxscores = clean_player_rows(boxscores)
    boxscores = convert_numeric_columns(boxscores)

    boxscores["season"] = SEASON
    boxscores["league"] = LEAGUE

    first_cols = [
        "season",
        "league",
        "game_id",
        "game_date",
        "matchup_slug",
        "home_away",
        "team_from_url",
        "opponent_from_url",
        "player",
    ]

    existing_first_cols = [col for col in first_cols if col in boxscores.columns]
    other_cols = [col for col in boxscores.columns if col not in existing_first_cols]

    boxscores = boxscores[existing_first_cols + other_cols]

    boxscores.to_csv(PROCESSED_OUTPUT, index=False, encoding="utf-8-sig")

    print("\nSaved processed player game boxscores:")
    print(PROCESSED_OUTPUT)
    print(boxscores.shape)

    print("\nColumns:")
    print(list(boxscores.columns))

    print("\nFirst 20 rows:")
    print(boxscores.head(20))

    print("\nDone.")


if __name__ == "__main__":
    main()