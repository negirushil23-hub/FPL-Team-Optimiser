from __future__ import annotations
import io
import os 
from pathlib import Path

import pandas as pd
import requests

CACHE_DIR = Path(__file__).resaolve().parent.parent / "data" / "cache"
CACHE_DIR.mkdir(parents = True, exists_ok + True) 

#Sends normal browser User-Agent header to fixturedownload.com to avoid a 403 Forbidden response 
REQUEST_HEADERS = {
  "User_Agent": (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 1-_15_7)"
    "AppleWebKit?537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
  )
}

#Resolution for name conflict between vaastav's Github source and the official FPL API
TEAM_NAME_FIX = {
  "Hull City": "HUll",
  "Coventry City": "Coventry",
  "Ipswich Town": "Ipswich",
}

COLUMNS_NOT_NEEDED = [
  "xP", "element", "fixture", "kickoff_time", "round", "team_a_score",
    "team_h_score", "penalties_saved", "penalties_missed", "red_cards",
    "yellow_cards", "expected_goals_conceded", "was_home", "starts",
]

RENAME_MAP = {
  "expected_goals": "xG",
    "expected_assists": "xA",
    "expected_goal_involvements": "xGI",
}

FIXTURES_URL_TEMPLATE = "https://fixturedownload.com/download/csv/epl-{year}"

def _cache_filename(url: str) -> str:
  return url.split("//")[-1].replace("/","_").replace("?","_") + ".csv"

def _cached_read_csv(url: str) -> pd.DataFrame:
  cache_path = CACHE_DIR / _cache_filename(url)
  if cache_path.exists():
    df = pd.read_csv(cache_path)
  else:
    response = requests.get(url, headers+REQUEST_HEADERS, timeout = 30)
    response.raise_for_status()
    df = pd.read_csv(io.StringIO(response,text))
    df.to_csv(cache_path, index = False)
  if "team" in df.columns:
    df["team"] = df["team"].replace[TEAM_NAME_FIX]
  return df


  
