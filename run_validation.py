import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.base import clone
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline 

from src.data_collection import TrainData
from src.feature_engineering import add_derived_features, correlated_features, drop_leaky_columns
from src.models import select_best_model
from src.run_pipeline import CANDIDATE_TRANSFORMERS, POSITION_CORR_THRESHOLDS, TRAINING_REFERENCE

warnings.filterwarnings("ignore", category = FutureWarning)

FORM_RANGE = 4
MIN_TRAIN_WEEKS = 10
CANDIDATE_MODELS = [Ridge(), LGBMRegressor(verbose = -1)]
RESULTS_DIR = Path("results")

def build_rows():
  frames, week_key = [], []
  for season_number, (season, gameweeks) in enumerate(TRAINING_REFERENCE):
    for gw in gameweeks:
      rows = TrainData(gw = gw, season = season, form_range = FORM_RANGE).df.copy()
      rows["gw"] = f"{season}_gw{gw}"
      frames.append(rows)
      week_key.extend([season_number * 100 + gw] * len(rows))
  all_rows = pd.concat(frames)
  if "total_points" not in all_rows.columns:
    raise SystemExit("No total_points column in the form data, so there is no baseline to compare against.")
  form_points = all_rows["total_points"].fillna(0).to_numpy()
  all_rows = drop_leaky_columns(add_derived_features(all_rows))
  return all_rows, np.array(week_key), form_points

def fit_positions(all_rows):
  fitted = {}
  for position, threshold in POSITION_CORR_THRESHOLDS.items():
    pos_rows = all_rows[all_rows.position == position].drop(columns = ["position", "gw"])
    features = correlated_features(pos_rows, "points_scored", threshold)
    fitted[position] = select_best_model(
      pos_rows[features + ["points_scored"]], position, CANDIDATE_MODELS, CANDIDATE_TRANSFORMERS
    )
  return fitted

def walk_forward(pos_rows, week_key, form_points, template, threshold):
  weeks = sorted(set(week_key))
  test_weeks = weeks[MIN_TRAIN_WEEKS:]
  if not test_weeks:
    raise SystemExit(f"Only {len(weeks)} gameweeks of data, need more than {MIN_TRAIN_WEEKS}.")
  weekly = []
  for week in test_weeks:
    earlier, this_week = week_key < week, week_key == week
    train, test = pos_rows[earlier], pos_rows[this_week]
    features = correlated_features(train, "points_scored", threshold)
    model = clone(template)
    model.fit(train[features].fillna(0), train["points_scored"])
    predicted = model.predict(test[features].fillna(0))
    actual = test["points_scored"].to_numpy()
    weekly.append({
      "week_key": week,
      "rows": int(this_week.sum()),
      "model_error": np.abs(actual - predicted).sum(),
      "baseline_error": np.abs(actual - form_points[this_week]).sum(),
    })
  return pd.DataFrame(weekly)

def walk_forward_all_candidates(pos_rows, week_key, form_points, threshold):
  scores = {}
  for model in CANDIDATE_MODELS:
    for transformer in CANDIDATE_TRANSFORMERS:
      steps = [("preprocessor", clone(transformer))] if transformer is not None else []
      steps.append(("regressor", clone(model)))
      weekly = walk_forward(pos_rows, week_key, form_points, Pipeline(steps), threshold)
      name = model.__class__.__name__ + " + " + (
        transformer.__class__.__name__ if transformer is not None else "none")
      scores[name] = weekly["model_error"].sum() / weekly["rows"].sum()
  return scores

def main():
  print("Building training rows...")
  all_rows, week_key, form_points = build_rows()

  print("Picking a model for each position...")
  fitted = fit_positions(all_rows)

  summary, weekly_tables, candidate_rows = [], [], []
  for position, model in fitted.items():
    in_position = (all_rows.position == position).to_numpy()
    pos_rows = all_rows[in_position].drop(columns = ["position", "gw"])
    pos_week_key, pos_form = week_key[in_position], form_points[in_position]
    actual = pos_rows["points_scored"].to_numpy()

    print(f"Walk-forward for {position}...")
    template = clone(model._initialize_pipeline())
    weekly = walk_forward(pos_rows, pos_week_key, pos_form, template, POSITION_CORR_THRESHOLDS[position])
    tested = weekly["rows"].sum()

    label = model.regressor.__class__.__name__
    label += " + " + (model.transformer.__class__.__name__ if model.transformer is not None else "none")
    summary.append({
      "position": position,
      "model": label,
      "rows": len(pos_rows),
      "baseline_all_rows": np.abs(actual - pos_form).mean(),
      "random_kfold": model.cross_val_score(),
      "baseline_walk_forward_weeks": weekly["baseline_error"].sum() / tested,
      "walk_forward": weekly["model_error"].sum() / tested,
    })
    weekly["position"] = position
    weekly["season"] = [TRAINING_REFERENCE[k // 100][0] for k in weekly["week_key"]]
    weekly["gw"] = weekly["week_key"] % 100
    weekly["model_mae"] = weekly["model_error"] / weekly["rows"]
    weekly["baseline_mae"] = weekly["baseline_error"] / weekly["rows"]
    weekly_tables.append(weekly[["position", "season", "gw", "rows", "model_mae", "baseline_mae"]])

    if "--all-candidates" in sys.argv:
      print(f"All candidates for {position}...")
      scores = walk_forward_all_candidates(pos_rows, pos_week_key, pos_form, POSITION_CORR_THRESHOLDS[position])
      candidate_rows.extend({"position": position, "candidate": name, "walk_forward": mae}
                            for name, mae in scores.items())

  summary = pd.DataFrame(summary)
  RESULTS_DIR.mkdir(exist_ok = True)
  summary.round(3).to_csv(RESULTS_DIR / "validation_summary.csv", index = False)
  pd.concat(weekly_tables).round(3).to_csv(RESULTS_DIR / "walk_forward_by_week.csv", index = False)

  print()
  print(f"Mean absolute error in points. Walk-forward scores every gameweek after the first {MIN_TRAIN_WEEKS}.")
  print()
  print("| Position | Model | Baseline (all rows) | Random K-fold | Baseline (walk-forward weeks) | Walk-forward |")
  print("|---|---|---|---|---|---|")
  for row in summary.itertuples():
    print(f"| {row.position} | {row.model} | {row.baseline_all_rows:.3f} | {row.random_kfold:.3f} "
          f"| {row.baseline_walk_forward_weeks:.3f} | {row.walk_forward:.3f} |")
  print()
  if candidate_rows:
    candidates = pd.DataFrame(candidate_rows).sort_values(["position", "walk_forward"]).round(3)
    candidates.to_csv(RESULTS_DIR / "walk_forward_all_candidates.csv", index = False)
    print("Walk-forward MAE for every model and transformer, lowest first:")
    print(candidates.to_string(index = False))
    print()
  print(f"Saved to {RESULTS_DIR}/validation_summary.csv and {RESULTS_DIR}/walk_forward_by_week.csv")

if __name__ == "__main__":
  main()
