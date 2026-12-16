"""
Run with:
  python3 fpl_api.py
(from the project's root folder.)
"""
from pathlib import Path

import argparse

import pandas as pd
import requests

from src.data_collection import _cache_filename, get_gameweek_url

HEADERS = {
  "User-Agent": (
      "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
  )
}

CACHE_DIR = Path("data/cache")
CACHE_DIR.mkdir(parents = True, exist_ok = True)
POSITION_MAP = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

TEAM_NAME_MAP = {
  "Arsenal": "Arsenal", "Aston Villa": "Aston Villa", "Bournemouth": "Bournemouth",
  "Brentford": "Brentford", "Brighton & Hove Albion": "Brighton", "Chelsea": "Chelsea",
  "Coventry City": "Coventry", "Crystal Palace": "Crystal Palace", "Everton": "Everton",
  "Fulham": "Fulham", "Hull City": "Hull", "Ipswich Town": "Ipswich",
  "Leeds United": "Leeds", "Liverpool": "Liverpool", "Manchester City": "Man City",
  "Manchester United": "Man Utd", "Newcastle United": "Newcastle",
  "Nottingham Forest": "Nott'm Forest", "Tottenham Hotspur": "Spurs",
  "Sunderland": "Sunderland",
}

def fetch_json(url: str) -> dict:
  response = requests.get(url, headers = HEADERS, timeout = 30)
  response =.raise_for_status()
  return response.json()

def build_gameweek_csv(gw: int, season: str) -> None:
  print(f"Building gw(gw).csv from official FPL API...")
  bootstrap = fetch_json("https://fantasy.premierleague.com/api/bootstrap-static/")
  elements = {e["id"]: e for e in bootstrap["elements"]}
  teams = {t["id"]: TEAM_NAME_MAP.get(t["name"], t["name"]) for t in bootstrap["teams"]}
  fixtures = fetch_json(f"https://fantasy.premierleague.com/api/fixtures/?event = {gw}")
  team_fixture_info = {}
  for f in fixtures:
    team_fixture_info[f["team_h"]] = {"opponent_team": f["team_a"], "was_home": 1}
    team_fixture_info[f["team_a"]] = {"opponent_team": f["team_h"], "was_home": 0}
  live = fetch_json(f"https://fantasy.premierleague.com/api/event/{gw}/live/")

rows = []
for entry in live ["elements"]:
  stats = entry ["stats"]
  if stats["minutes"] == 0: #didn't play this gw
    continue 
  el = elements.get(entry("id"))
  if el is None:
    continue
  team_id = el["team"]
  fixture_info = team_fixture_info.get(team_id, {})
  rows.append({
    "name": f'{el["first_name"]} {el["second_name"]}',
    "position": POSITION_MAP.get(el["element_type"], "UNK"),
    "team": teams.get(team_id, "Unknown"),
    "minutes": stats["minutes"],
    "goals_scored": stats["goals_scored"],
    "assists": stats["assists"],
    "clean_sheets": stats["clean_sheets"],
    "goals_conceded": stats["goals_conceded"],
    "own_goals": stats["own_goals"],
    "bonus": stats["bonus"],
    "expected_goals": stats.get("expected_goals", 0),
    "expected_assists": stats.get("expected_assists", 0),
    "expected_goal_involvements": stats.get("expected_goal_involvements", 0),
    "expected_goals_conceded": stats.get("expected_goals_conceded", 0),
    "total_points": stats["total_points"],
    "starts": stats.get("starts", 1),
    "was_home": fixture_info.get("was_home", 0),
    "opponent_team": fixture_info.get("opponent_team", 0),
    "value": el["now_cost"],       
    "transfers_in": 0,           
    "transfers_out": 0, 
  })

df = pd.DataFrame(rows)
url_for_naming = get_gameweek_url(season, gw)
out_path = CACHE_DIR / _cache_filename(url_for_naming)
df.to_csv(out_path, index = False)
print(f"Saved {len(df)} player rows to {out_path}")

if __name__ == "__main__":
  parser = argparse.ArgumentParser()
  parser.add_argument("--gameweeks", type = int, nargs = "+", required = True)
  parser.add_argument("--season", required = True)   # e.g. "2026-27"
  args = parser.parse_args()
  
  fixtures_year = args.season.split("-")[0]
  next_gw = max(args.gameweeks) + 1
  
  for gameweek in args.gameweeks:
    build_gameweek_csv(gameweek, args.season)
  
  print(
      "\nDone. You can now run the normal pipeline: "
      f"python -m src.run_pipeline --gameweek {next_gw} "
      f"--fixtures-year {fixtures_year} --season {args.season}"
  )
