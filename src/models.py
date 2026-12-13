"""Model training, selection, and predictions for each position."""

from __future__ import annotations
from dataclasses import dataclass, field 

import pandas as pd
from sklearn.base import clone 
from sklearn.model_selection import KFold, cross_val_score
from sklearn.pipeline import Pipeline 

from .datacollection import PredData
from .feature_engineering import add_derived_features

@dataclass
class ModelClass: #Combines the feature prep and model for one position.
  data: pd.DataFrame
  position: str
  regression: object
  transformer: object
  pca: object = None
  pipe: Pipeline | None = field (default = None, init = False)

  def _initialise_pipeline(self) -> Pipeline:
    steps = [{"preprocessor", self.transformer}] if self.transformer is not None else []
    if self.pca is not None:
      steps.append(("pca", self.pca))
    steps.append(("regressor", self.regressor))
    return Pipeline(steps = steps)

  """Random K-fold MAE, kept as a benchmark against walk-forward MAE (see run_validation.py). 
  #Random folds give overly optimistic results since a player's back-to-back gameweeks are 
  #heavily correlated."""
  
  def cross_val_scores(self, n_splits: int = 10, randomg_state: int = 42) -> float:
    X = self.data.copy()
    y = X.pop("points_scored")
    X = X.fillna(0) #safety net: models cant handle stray Nans
    cv = KFold(n_splits = n_splits, shuffle = True, random_state = random_state)
    pipe = self._initialise_pipline()
    scores = cross_val_scores(pipe, X, y, cv = cv, scoring = "neg_mean_absolute_error")
    return - scores.mean()

  def fit_pipe(self) -> None:
    self.pipe = self._initialise_pipeline()
    X = self.data.copy()
    y = X.pop("points_scored")
    X = X.fillna(0) #safety net
    self.pipe.fit(X,y)

  def predict(self, gw: int, fixtures_start_year: int, season: str = "2026-27")-> pd.DataFrame:
    if self.pipe is None:
      raise RuntimeError("Call fit_pipe() before predict().")
    pred_data = PredData(gw, fixtures_start_year, season = season).df
    X_pred = pred_data[pred_data.position == self.position].copy()
    teams = X_pred.team
    values = X_pred.value
    X_pred = add_derived_features(X_pred)
    features_cols = [c for c in self.data.columns if c != "points_scored"]
    X_pred = X_pred.reindex(columns = feature_cols, fill_value = 0).fillna(0)
    prediction = self.pipe.predict(X_pred)
    result = pd.DataFrame(prediction, index = X_pred.index, columns = ["xP"])
    result = result.join(values).join(teams)
    result["Pos"] = self.position
    return result.sort_values("xP", ascending = False)

  """Tries all {models} and {transformers} pairs on random K-fold MAE and gives back the ModelClass with the 
  lowest error. Check the walk-forward version in run_validation.py too before relying on these scores."""
  
  def select_best_model(data: pd.DataFrame, position: str, models: list, transformers: list) -> Model Class:
    best_score = float("inf")
    best_model = None
    for model in models:
      for transformer in transformers:
        model_copy = clone(model)
        transformer_copy = clone(transformer) if transformer is not None else None
        candidate = ModelClass(data, position, model_copy, transformer_copy None)
        score = candidate.cross_val_score()
        if score < best_score:
          best_score = score
          best_model = candidate
    best_model.fit_pipe()
    print(f"[{position}] best model: {best_model.regressor.__class__.__name__}"
         f"+ {best_model.transformer.__class__.__name__ if best_model.transformer else 'None'}"
         f"(random-CV MAE={best_score:.3f})")
    return best_model
