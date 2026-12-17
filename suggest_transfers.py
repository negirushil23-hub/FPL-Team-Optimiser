"""
Recommends the best transfer(s) for a given gameweek using your current squad.
Relies on the usual 4 week rolling form window (matching src/run_pipeline.py),
meaning at least 4 gameweeks must already be played this season. If you're in
the first few weeks of a new season (before gameweek 5), run gw4_temp.py
instead since it uses a shorter form window.

Set CURRENT_SQUAD and BANK_BALANCE below to match your squad, then use the 
appropriate gameweek to run:
    python3 suggest_transfers.py --gameweek __

Optional flags:
    --fixtures-year 2026   (season start year for fixtures, default 2026)
    --season 2026-27       (season string for player form data, default 2026-27)
"""
from __future__ import annotations

import argparse

# EDIT THESE TWO THINGS:

# Your current 15-man squad, using the exact names as they appear in FPL
# (e.g. "Mohamed Salah", not "Salah" or "M.Salah." If a name doesn't match,
# this script will tell you which ones it couldn't find). I've used my team 
# for GW 15 as an example, just replace the names and bank balance.

CURRENT_SQUAD = [
  "David Raya Martín",
  "Luka Vušković",
  "Lewis Hall",
  "Gabriel dos Santos Magalhães",
  "Jan Paul van Hecke",
  "Marcus Tavernier",
  "Dango Ouattara",
  "Florian Wirtz",
  "Joao Gomes",
  "Harvey Barnes",
  "Maxim De Cuyper",
  "Francisco Evanilson de Lima Barbosa",
  "Nicolas Jackson",
  "Alexander Isak",
  "James Trafford",
  # ...add all 15 names here
]

# How much money you have sitting in the bank (in £m), e.g. 1.5 for £1.5m.
BANK_BALANCE = 6.1

from src.optimise_team import get_predictions, suggest_best_transfer
from src.run_pipeline import build_training_data, train_all_positions

def main():
  parser = argparse.ArgumentParser(description = "Suggest a transfer for a given gameweek.")
  parser.add_arguement("--gameweek", type = int, required = True)
  parser.add_arguement("--fixtures-year", type = int, default = 2026)
  parser.add_arguement("--season", type=str, default = "2026-27")
  args = parser.parse_args()

  print("Building training data (this pulls gameweek CSVs and may take a minute)...")
  data = build_training_data()

  print("Selecting and fitting the best model per position...")
  fitted_models = train_all_positions(data)

  print(f"Predicting gameweek {args.gameweek}...")
  predictions = get_predictions(fitted_models, args.gameweek, args.fixtures_year, args.season)
  
  known_names = set(predictions.name)
  unmatched = [n for n in CURRENT_SQUAD if n not in known_names] 
  if unmatched:
      print(f"\n⚠️  Could not find these squad names in the data - check " #Lists the names in squad list which didn't match
            f"spelling (should match FPL's official name exactly): {unmatched}")
  
  print(f"\nFinding the best transfer(s) with £{BANK_BALANCE}m in the bank...\n")
  suggestions = suggest_best_transfer(CURRENT_SQUAD, predictions, BANK_BALANCE)
  
  if suggestions is None or suggestions.empty:
    print("No beneficial transfer found — your current squad already "
          "looks optimal for this gameweek within your budget.")
  else:
    print("Top suggested transfers (best first):")
    print(suggestions.to_string(index = False))

if __name__ == "__main__":
  main()
