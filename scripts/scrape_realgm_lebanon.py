import time
from io import StringIO
from pathlib import Path

import pandas as pd
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


BASE_DIR = Path("data/raw/realgm")
BASE_DIR.mkdir(parents=True, exist_ok=True)

SEASON = "2025-2026"
LEAGUE = "Lebanese Division A"

PLAYER_STATS_URL = "https://basketball.realgm.com/international/league/95/Lebanese-Division-A/stats"
TEAM_STATS_URL = "https://basketball.realgm.com/international/league/95/Lebanese-Division-A/team-stats"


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
        browser = p.chromium.launch(
            headless=False,
            slow_mo=100
        )

        page = browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 768}
        )

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
        except PlaywrightTimeoutError:
            print("Page load timeout, continuing with available HTML...")

        try:
            page.wait_for_selector("table", timeout=20000)
        except PlaywrightTimeoutError:
            print("Table selector timeout, continuing anyway...")

        time.sleep(5)

        html = page.content()
        browser.close()

        return html


def scrape_table(url):
    html = get_html_with_browser(url)

    tables = pd.read_html(StringIO(html))

    if len(tables) == 0:
        raise Exception(f"No tables found at {url}")

    biggest_table = max(tables, key=lambda table: table.shape[0])

    df = clean_columns(biggest_table)
    df["source"] = url

    return df


def scrape_player_stats():
    df = scrape_table(PLAYER_STATS_URL)

    df["season"] = SEASON
    df["league"] = LEAGUE

    first_cols = ["season", "league"]
    other_cols = [col for col in df.columns if col not in first_cols]
    df = df[first_cols + other_cols]

    return df


def scrape_team_stats():
    df = scrape_table(TEAM_STATS_URL)

    df["season"] = SEASON
    df["league"] = LEAGUE
    df["stat_type"] = "Averages"
    df["split"] = "Team Totals"

    first_cols = ["season", "league", "stat_type", "split"]
    other_cols = [col for col in df.columns if col not in first_cols]
    df = df[first_cols + other_cols]

    return df


def main():
    print("Scraping RealGM Lebanese Division A player stats...")
    player_stats = scrape_player_stats()

    player_path = BASE_DIR / "realgm_lebanon_player_stats_2025_2026.csv"
    player_stats.to_csv(player_path, index=False, encoding="utf-8-sig")

    print(f"Saved player stats: {player_stats.shape} -> {player_path}")

    time.sleep(2)

    print("Scraping RealGM Lebanese Division A team stats...")
    team_stats = scrape_team_stats()

    team_path = BASE_DIR / "realgm_lebanon_team_stats_2025_2026.csv"
    team_stats.to_csv(team_path, index=False, encoding="utf-8-sig")

    print(f"Saved team stats: {team_stats.shape} -> {team_path}")

    print("Done.")


if __name__ == "__main__":
    main()