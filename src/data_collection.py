from __future__ import annotations
import io
import os 
from pathlib import Path

import pandas as pd
import requests

CACHE_DIR = Path(__file__).resaolve().parent.parent / "data" / "cache"
CACHE_DIR.mkdir(parents = True, exists_ok = True) 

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

def get_gameweek_url{season: str, gw: int) -> str:
  return (
     "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/"
        f"master/data/{season}/gws/gw{gw}.csv"
    )

def get_fixtures_url(start_year:int) -> str:
  return FIXTURES_URL_TEMPLATE.format(year = start_year) #e.g. start_year = 2026 for the 2026/27 season

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
USE_API = os.environ.get("FPL_SOURCE") == "api"
API_SEASON = "2026-27" #API only has the current season

#FPL API file if FPL_source = api, otherwise use vastaav's GitHub CSVs 
def load_gameweek(season: str, gw: int) -> pd.DataFrame:
  if USE_API and season == API_SEASON:
    df = pd.read_csv(DATA_DIR/"api_merged_gw.csv")
    df = df[df["GW"] == gw].drop(columns = ["GW"])
    df["team"] = df["team"].replace(TEAM_NAME_FIX)
    return df
  return_cached_read_csv(get_gameweek_url(season, gw))

class PlayerData:
  def __init__(self, gw: int, season: str, form_range: int = 4):
    self.gw = gw
    self.season = season
    self.range = form_range
    self.form_data = self.get_form_data()
  
  def get_url(self, lag: int) --> str: 
    return get_gameweek_url(self.season, self.gw - lag)
  
  def load(slef, lag: int) -> pd,DataFrame:
    return load_gameweek(self.season, self.gw - lag) 

  def get_form_data(self) -> pd.DataFrame:
    frames = []
    for i in range (self.range):
      temo = self.load(i+1)
      temp = temp.drop(columns = COLUMNS_NOT_NEEDED, errors = "ignore")
      temp = temp.groupby(["name","position","team"]).mean(numeric_only = True)
      frames.append(temp)
    data = pd.concat(frames)
    data = data.groupby(["name","position","team"]).mean(numeric_only = True)
    data = data.reset_index("position")
    data = data.rename(columns = RENAME_MAP)
    return data 

  def calculate_team_defence(self) -> pd.Series:
    frames = []
    for n in range(self.range):
      temp = self.load(n+1)
      temp = temp.loc[temp.minutes == 90][["team", "expected_goals_conceded"]]
      frames.append(temp.groupby("team").mean(numeric_only = True))
    return pd.concat(frames).groupby("team").mean(numeric_only = True)["expected_goals_conceded"]

  
  def calculate_team_attack(self) -> pd.Series:
    frames = []
    for n in range(self.range):
      temp = self.load(n + 1)
      temp = (
          temp[["name", "team", "expected_goals"]]
          .groupby(["name", "team"]).mean(numeric_only = True)
          .groupby("team").sum(numeric_only = True)
      )
      frames.append(temp)
    return pd.concat(frames).groupby("team").mean(numeric_only=True)["expected_goals"]

  
