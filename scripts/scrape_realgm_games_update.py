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

# Only keep games on or after this date. Used to scrape just the newest
# games instead of re-pulling/re-processing the whole season every time.
MIN_DATE = pd.Timestamp("2026-06-15")

BASE_URL = "https://basketball.realgm.com"
TEAMS_URL = "https://basketball.realgm.com/international/league/95/Lebanese-Division-A/teams"

EXISTING_GAME_RESULTS_FILE = PROCESSED_DIR / "game_results_2025_2026.csv"


def clean_columns(df):
    df = df.copy()

    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
        .str.replace("#", "rank", regex=False)
        .str.replace("%", "_pct", regex=False)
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
    print("Getting RealGM team schedule links...")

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


def get_team_name_from_url(url):
    match = re.search(r"/team/\d+/([^/]+)/schedule", url)

    if match:
        return match.group(1).replace("-", " ").strip()

    return "Unknown Team"


def find_schedule_table(tables):
    for table in tables:
        cols = [str(c).strip().lower() for c in table.columns]

        if "date" in cols and "opponent" in cols and "result" in cols:
            return table

    return None


def scrape_one_team_schedule(url):
    team_from_url = get_team_name_from_url(url)

    print(f"Scraping schedule: {team_from_url}")

    html = get_html_with_browser(url)
    tables = pd.read_html(StringIO(html))

    schedule_table = find_schedule_table(tables)

    if schedule_table is None:
        print(f"No schedule table found for: {team_from_url}")
        return pd.DataFrame()

    df = clean_columns(schedule_table)

    df["team_from_url"] = team_from_url
    df["season"] = SEASON
    df["league"] = LEAGUE
    df["source"] = url

    return df


def parse_game_date(date_str):
    """
    RealGM schedule dates are often missing the year (e.g. 'Jun 15') or use
    varying formats. Try a direct parse first; if that fails or comes back
    with the wrong/default year, retry with the season YEAR appended.
    """
    date_str = str(date_str).strip()

    parsed = pd.to_datetime(date_str, errors="coerce")

    if pd.isna(parsed):
        parsed = pd.to_datetime(f"{date_str} {YEAR}", errors="coerce")

    return parsed


def parse_result_score(result):
    result = str(result).strip()

    if result.lower() in ["preview", "nan", "none", ""]:
        return pd.Series([None, None, None])

    win_loss = None

    if result.startswith("W"):
        win_loss = "W"
    elif result.startswith("L"):
        win_loss = "L"

    score_match = re.search(r"(\d+)\s*-\s*(\d+)", result)

    if not score_match:
        return pd.Series([win_loss, None, None])

    first_score = int(score_match.group(1))
    second_score = int(score_match.group(2))

    return pd.Series([win_loss, first_score, second_score])


def clean_team_name_from_url_name(name):
    name = str(name).replace("-", " ").strip()

    known_names = [
        "Sporting Al Riyadi Beirut",
        "Sagesse Al Hekmeh Beirut",
        "Homenetmen Beirut",
        "Antonine",
        "Central Al Markaziyyah",
        "Beirut Club",
        "Nadim Souaid Academy",
        "Antranik Beirut",
        "Champville",
        "Hoops Club",
        "Chabeb El Batroun",
        "Tadamon Zouk",
    ]

    for clean_name in known_names:
        if name.lower() == clean_name.lower():
            return clean_name

    return name


def parse_home_away_and_scores(row):
    team_name = row["team_name"]
    opponent_raw = str(row["opponent"]).strip()

    team_result = row["team_result"]
    score_1 = row["score_1"]
    score_2 = row["score_2"]

    if opponent_raw.startswith("@"):
        venue_type = "away"
        opponent = opponent_raw.replace("@", "", 1).strip()
        home_team = opponent
        away_team = team_name

        if team_result == "W":
            away_score = max(score_1, score_2)
            home_score = min(score_1, score_2)
        else:
            away_score = min(score_1, score_2)
            home_score = max(score_1, score_2)

    elif opponent_raw.startswith("v."):
        venue_type = "home"
        opponent = opponent_raw.replace("v.", "", 1).strip()
        home_team = team_name
        away_team = opponent

        if team_result == "W":
            home_score = max(score_1, score_2)
            away_score = min(score_1, score_2)
        else:
            home_score = min(score_1, score_2)
            away_score = max(score_1, score_2)

    else:
        venue_type = "unknown"
        opponent = opponent_raw
        home_team = None
        away_team = None
        home_score = None
        away_score = None

    return pd.Series([venue_type, opponent, home_team, away_team, home_score, away_score])


def process_games(raw_games):
    df = raw_games.copy()

    df["team_name"] = df["team_from_url"].apply(clean_team_name_from_url_name)

    df[["team_result", "score_1", "score_2"]] = df["result"].apply(parse_result_score)

    df = df.dropna(subset=["score_1", "score_2"]).copy()

    df[
        [
            "venue_type",
            "opponent_clean",
            "home_team",
            "away_team",
            "home_score",
            "away_score",
        ]
    ] = df.apply(parse_home_away_and_scores, axis=1)

    df["home_score"] = pd.to_numeric(df["home_score"], errors="coerce")
    df["away_score"] = pd.to_numeric(df["away_score"], errors="coerce")

    df["winner"] = None
    df.loc[df["home_score"] > df["away_score"], "winner"] = df["home_team"]
    df.loc[df["away_score"] > df["home_score"], "winner"] = df["away_team"]

    df["point_difference"] = df["home_score"] - df["away_score"]

    df["team_pair"] = df.apply(
        lambda row: "_".join(sorted([str(row["home_team"]), str(row["away_team"])])),
        axis=1,
    )

    df["game_key"] = (
        df["date"].astype(str)
        + "_"
        + df["team_pair"]
        + "_"
        + df["home_score"].astype(int).astype(str)
        + "_"
        + df["away_score"].astype(int).astype(str)
    )

    df = df.drop_duplicates(subset=["game_key"]).reset_index(drop=True)

    df["_parsed_date"] = df["date"].apply(parse_game_date)

    before_count = len(df)
    df = df[df["_parsed_date"].notna() & (df["_parsed_date"] >= MIN_DATE)].copy()
    after_count = len(df)

    print(
        f"\nDate filter: keeping games on/after {MIN_DATE.date()} "
        f"-> {after_count} of {before_count} scraped games matched."
    )

    df = df.drop(columns=["_parsed_date"])

    final_cols = [
        "season",
        "league",
        "date",
        "home_team",
        "away_team",
        "home_score",
        "away_score",
        "winner",
        "point_difference",
        "venue",
        "record",
        "team_name",
        "opponent_clean",
        "team_result",
        "source",
        "game_key",
    ]

    existing_cols = [col for col in final_cols if col in df.columns]
    df = df[existing_cols]

    return df


def main():
    schedule_links = get_team_schedule_links()

    all_team_schedules = []

    for url in schedule_links:
        team_df = scrape_one_team_schedule(url)

        if not team_df.empty:
            all_team_schedules.append(team_df)

        time.sleep(2)

    if len(all_team_schedules) == 0:
        raise Exception("No team schedules were scraped.")

    raw_games = pd.concat(all_team_schedules, ignore_index=True)

    raw_output = RAW_DIR / "realgm_lebanon_team_schedules_raw_2025_2026.csv"
    raw_games.to_csv(raw_output, index=False, encoding="utf-8-sig")

    new_games = process_games(raw_games)

    processed_output = EXISTING_GAME_RESULTS_FILE

    if processed_output.exists():
        existing_games = pd.read_csv(processed_output)

        before_existing = len(existing_games)

        combined = pd.concat([existing_games, new_games], ignore_index=True)
        combined = combined.drop_duplicates(subset=["game_key"], keep="first").reset_index(drop=True)

        added = len(combined) - before_existing

        print(f"\nExisting games: {before_existing}")
        print(f"New games scraped (post-filter): {len(new_games)}")
        print(f"Genuinely new games added after dedup: {added}")

        combined.to_csv(processed_output, index=False, encoding="utf-8-sig")
        processed_games = combined
    else:
        print("\nNo existing game_results_2025_2026.csv found - creating a new one.")
        new_games.to_csv(processed_output, index=False, encoding="utf-8-sig")
        processed_games = new_games

    print("\nSaved raw team schedules:")
    print(raw_output)
    print(raw_games.shape)

    print("\nSaved/updated processed game results:")
    print(processed_output)
    print(processed_games.shape)

    print("\nColumns:")
    print(list(processed_games.columns))

    print("\nFirst 15 games:")
    print(processed_games.head(15))

    print("\nDuplicate check:")
    print(processed_games.duplicated(subset=["date", "home_team", "away_team"]).sum())

    print("\nDone.")


if __name__ == "__main__":
    main()