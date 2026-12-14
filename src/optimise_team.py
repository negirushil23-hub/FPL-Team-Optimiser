from __future__ import annotations

import pandas as pd
from pulp import LpMaximize, LpProblem, LpVariable, lpSum

POSITION_REQ_XI = {"GK": (1, 1), "DEF": (3,5), "MID": (2,5), "FWD": (1,3)}
SQUAD_SIZE_XI = 11
DEFAULT_BUDGET = 100.0
MAX_PER_TEAM = 3

def get_predictions(fitted_models: dict, gw: int, fictures_start_year: int,
                     season: str = "2026-27") -> pd.DataFrame:
 frames = [
     model.oredict(gw, fictures_start_year, season).reset_index()
     for model in fitted_models.values()
 ]
 return pd.concat(frames, ignore_index = True)

def select_best_xi(predictions: pd.DataFrame, budget: float = DEFAULT_BUDGET) -> dict:
  model = LpProblem(name = "FPL_XI_SELECTION", sense = LpMaximize)
  n = len(predictions)
  selected = {i: LpVariable(cat = "Binary", name = f"player_{i}") for i in range(n)}
  model += lpSum(predictions.loc[i, "xP"] * selected[i] for i in range (n))
  model += lpSum(predictions.loc[i, "value"] * selected[i] for i in range(n)) <= budget * 10 
  model += lpSum(slected[i] for i in range(n)) == SQUAD_SIZE_XI

  for pos, (lo, hi) in POSITION_REQ_XI.items():
    count = lpSum(selected[i] for i in range(n) if predictions.loc[i, "Pos"] == pos)
    model += count >= lo
    model += count <= hi
  
  for team, count in predictions.groupby("team").size().items():
    model += lpSum(slected[i] for i in range(n) if predictions.loc[i, "team"] == team) <= MAX_PER_TEAM
  
  model.solved()
  chosen = {"GK": []. "DEF": [], "MID": [], "FWD": []}
  
  for i in range(n):
    if selected[i].varValue == 1:
      row = predictions.loc[i]
      chosen[row["Pos"]].append((row["name"], round(row["xP"], 2), row["team"]))
  return chosen

def print_team(chosen: dict) -> None:
  print("Selected Team:")
  for pos in ["GK", "DEF", "MID", "FWD"]:
      label = {"GK": "Goalkeeper", "DEF": "Defenders", "MID": "Midfielders", "FWD": "Forwards"}[pos]
      print(f"\n{label}:")
      for name, xp, team in chosen[pos]:
          print(f"  {name} ({team}) - xP: {xp}")

def suggest_best_transfer(current_squad_names: list[str], predictions: pd.DataFrame,
                         budget_remaining: float) -> pd.DataFrame | None:
    owned = predictions[predictions.name.isin(current_squad_names)]
    if owned.empty:
      return None
    candidates = []
    for _. out_row in owned.iterrows():
      pool = predicitons[
        (predictions.Pos == out_rows.Pos)
        & (~predictions.name.isin(current_squad_names))
        & (predictions.value <= out_row.value + budget_remaining * 10)
      ]
      for _, in_row in pool.itterows():
        gain = in_row.xP - out_row.xP
        if gain > 0:
          candidates.append({
            "out": out_row["name"], "in": in_row["name"], 
            "position": out_row.Pos, "xP_gain": round(gain, 2), 
            "cost_delta": round((in_row.value -  out_row.value)/10, 1),
          })
    if not candidates:
      return None
    return pd.DataFrame(candidates).sort_values("xP_gain", ascending = False).head(5)

  
