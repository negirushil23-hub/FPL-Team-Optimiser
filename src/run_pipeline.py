from __future__ import annotations

import argparse

import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import PowerTransformer, StandardScaler
from .data_collection import TrainData
from .feature_engineering import add_derived_features, correlated_features, drop_leaky_columns
from .models import select_best_model
from .optimize_team import get_predictions, print_team, select_best_xi
