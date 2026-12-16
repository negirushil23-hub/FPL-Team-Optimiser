import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

BASE = "https://fantasy.premierleague.com/api"
HEADERS = {"User-Agent": "Mozilla/5.0 (fpl-predictor portfolio project)"}
CACHE = Path("data/api_cache")
POSITIONS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

def get(path, cache_name=None, max_age_hours=6):
  if cache_name:
    f = CACHE / cache_name
    if f.exists() and (time.time() - f.stat().st_mtime) < max_age_hours * 3600:
      return json.loads(f.read_text())
  r = requests.get(f"{BASE}/{path}", headers = HEADERS, timeout = 30)
  r.raise_for_status()
  data = r.json() # fials loudly if FPL send back HTML instead of JSON
  if cache_name:
    CACHE.mkdir(parents = True, exist_ok = True)
    (CACHE / cache_name).write_text(json.dumps(data))
  return data

def player_history(pid):
  return get(f"element-summary/{pid}/", f"player_{pid}.json")["history"]

def main(target_gw):
  boot = get("bootstrap-static/", "bootstrap.json")
  teams = {t["id"]: t["name"] for t in boot["teams"]}
  players = pd.DataFrame(boot["elements"])
  
  finished = {e["id"] for e in boot["events"] if e["finished"]} #Only train on gameweeks which have been concluded
  missing = set(range(1, target_gw)) - finished
  if missing:
    print(f"Warning: GWs {sorted(missing)} are not finished yet; they'll be excluded.")
  with ThreadPoolExecutor(max_workers = 8) as pool:
    histories = list(pool.map(player_history, players["id"])) 
  rows = []
  for pid, hist in zip(players["id"], histories):
    rows.extend(h for h in hist if h["round"] < target_gw and h["round"] in finished)
  gw = pd.DataFrame(rows)
  info = players.set_index("id")
  gw["name"] = gw["element"].map(info["first_name"] + " " + info["second_name"])
  gw["position"] = gw["element"].map(info["element_type"]).map(POSITIONS)
  gw["team"] = gw["element"].map(info["team"]).map(teams)
  gw["opponent_team"] = gw["opponent_team"]  # stays a numeric team id, same as vaastav
  gw["GW"] = gw["round"]
  num_cols = ["influence", "creativity", "threat", "ict_index", "expected_goals",
              "expected_assists", "expected_goal_involvements", "expected_goals_conceded"]
  gw[num_cols] = gw[num_cols].apply(pd.to_numeric, errors = "coerce")
  gw = gw.sort_values(["GW", "kickoff_time", "element"]).reset_index(drop = True)
  gw.to_csv("data/api_merged_gw.csv", index = False)

  fx = pd.DataFrame(get("fixtures/", "fixtures.json"))
  fx = fx.dropna(subset = ["event"])  # postponed games with no GW yet
  out = pd.DataFrame({
    "Match Number": fx["id"],
    "Round Number": fx["event"].astype(int),
    "Date": pd.to_datetime(fx["kickoff_time"]).dt.strftime("%d/%m/%Y %H:%M"),
    "Location": "",
    "Home Team": fx["team_h"].map(teams),
    "Away Team": fx["team_a"].map(teams),
    "Result": [f"{h} - {a}" if done else "" for h, a, done in
               zip(fx["team_h_score"].fillna(0).astype(int),
                   fx["team_a_score"].fillna(0).astype(int), fx["finished"])],
  })
  out.to_csv("data/api_fixtures.csv", index = False)
  nxt = out[out["Round Number"] == target_gw]
  counts = pd.concat([nxt["Home Team"], nxt["Away Team"]]).value_counts()
  print(f"Training rows: {len(gw)} across GWs {gw['GW'].min()}-{gw['GW'].max()}")
  print(f"GW{target_gw} fixtures: {len(nxt)}")
  if (counts > 1).any():
    print("Double gameweek:", ", ".join(counts[counts > 1].index))
  blank = set(teams.values()) - set(counts.index)
  if blank:
    print("Blank gameweek:", ", ".join(sorted(blank)))

if __name__ == "__main__":
  ap = argparse.ArgumentParser()
  ap.add_argument("--gw", type=int, required = True)
  main(ap.parse_args().gw)
