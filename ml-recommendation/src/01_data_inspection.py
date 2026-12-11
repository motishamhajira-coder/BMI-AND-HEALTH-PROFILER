import pandas as pd
from pathlib import Path

# Project directories
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"

# Dataset names
files = [
    "DEMO_L",
    "BMX_L",
    "DR1TOT_L",
    "DR2TOT_L",
    "PAQ_L",
    "SLQ_L",
    "MCQ_L",
    "DBQ_L"
]

datasets = {}

# Load datasets
for file in files:

    path = DATA_DIR / f"{file}.xpt"

    if not path.exists():
        print(f"File not found: {path}")
        continue

    df = pd.read_sas(path, format="xport")

    datasets[file] = df

    print("\n===================================")
    print("DATASET:", file)
    print("===================================")

    # Dataset dimensions
    print("Shape:", df.shape)

    # First five rows
    print("\nFirst five records:")
    print(df.head())

    # Column names
    print("\nColumns:")
    print(df.columns.tolist())

    # Missing values
    print("\nMissing values:")
    print(df.isnull().sum().sort_values(ascending=False).head(15))

    # Duplicate records
    print("\nDuplicate rows:", df.duplicated().sum())

    # Duplicate participant IDs
    print("Duplicate SEQN:", df["SEQN"].duplicated().sum())

    # Data types
    print("\nData types:")
    print(df.dtypes)