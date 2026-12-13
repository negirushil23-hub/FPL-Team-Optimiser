"""Adding new features and filtering the appropriate ones for each position"""
from __future__ import annotations 
import pandas as pd

ABSOLUTE_FEATURES_DROP = [
  "total_points", "assists", "goals_scored", "bonus", "clean_sheets",
  "goals_conceded", "own_goals", "transfers_out", "transfers_in",
]

def add_derived_features(data: pd.DataFrame) -> pd.DataFrame:
  data = data.copy()
  data["opponent_xG_difference"] = data["opponent_xG"] - data["opponent_xGC"]
  data["team_xG_difference"] = data["team_xG"] - data["team_xGC"]
  data["xG_fraction"] = data["xG"] / data["team_xG"]
  data["xA_fraction"] = data["xA"] / data["team_xG"]
  data["transfer_activity"] = data["transfer_in"] + data ["trandfer_out"]
  data = data.replace([float("inf"), float("-inf")], pd.NA)
  for col in ["xG_fraction", "xA_fraction"]:
      data[col] = pd.to_numeric(data[col], errors="coerce").fillna(0)
  return data

def drop_leaky_columns(data: pd.DataFrame) -> pd.DataFrame:
    keep = [c for c in data.columns if c not in ABSOLUTE_FEATURES_TO_DROP or c == "points_scored"]
    return data[keep]

def correlated_features(data: pd.DataFrame, target: str, threshold: float) -> list[str]:
  corr = data.corr(numeric_only = True)[target].drop(target)
  return corr[corr.abs() > threshold].index.tolist()
