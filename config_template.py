"""
config_template.py — Configuration template
============================================
SETUP INSTRUCTIONS:
  1. Copy this file and rename the copy to config.py
  2. Fill in your local paths and API key
  3. config.py is in .gitignore and will never be committed
"""

import os

# =============================================================
# PATHS — adjust to your local setup
# =============================================================
BASE_DIR           = r"C:\path\to\your\project"
NFIP_PATH          = os.path.join(BASE_DIR, "data", "raw", "FimaNfipPoliciesV2.parquet")
RAW_DATA_DIR       = os.path.join("data", "raw")
PROCESSED_DATA_DIR = os.path.join("data", "processed")
CENSUS_API_KEY     = "YOUR_CENSUS_API_KEY_HERE"

# =============================================================
# ANALYSIS PARAMETERS
# =============================================================
YEARS      = [2023, 2024]
STATE_CODE = "FL"    # primary case state — switch to "AZ" for control state

# =============================================================
# DEVELOPMENT MODE
# =============================================================
TEST_MODE = False    # True = use test sample instead of full parquet