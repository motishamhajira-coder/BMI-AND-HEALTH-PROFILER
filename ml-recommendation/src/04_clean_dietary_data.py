import pandas as pd
import numpy as np
from pathlib import Path

# Define project paths
BASE_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

# Create processed folder if it doesn't exist
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# SAS special missing-value representation
SAS_MISSING = 5.397605e-79

# Dietary datasets
files = {
    "DR1TOT_L": "DR1DRSTZ",
    "DR2TOT_L": "DR2DRSTZ"
}

for filename, status_column in files.items():

    print("\n" + "=" * 50)
    print("CLEANING:", filename)
    print("=" * 50)

    # Load original dataset
    path = RAW_DIR / f"{filename}.xpt"

    df = pd.read_sas(path, format="xport")

    print("Original shape:", df.shape)

    # Step 1: Replace SAS missing values
    df = df.replace(SAS_MISSING, np.nan)

    print("\nMissing values after conversion:")
    print(df.isnull().sum().sum())

    # Step 2: Check dietary recall status
    print("\nRecall status before filtering:")

    print(df[status_column].value_counts(dropna=False))

    # Step 3: Save cleaned complete dataset
    cleaned_path = (
        PROCESSED_DIR / f"{filename}_cleaned.csv"
    )

    df.to_csv(cleaned_path, index=False)

    # Step 4: Select reliable dietary records
    reliable_df = df[df[status_column] == 1].copy()

    print("\nReliable records:", len(reliable_df))

    # Step 5: Check nutritional variables
    nutrition_columns = [
        f"{filename[:3]}TKCAL",
        f"{filename[:3]}TPROT",
        f"{filename[:3]}TCARB",
        f"{filename[:3]}TFIBE",
        f"{filename[:3]}TTFAT"
    ]

    print("\nMissing nutritional values in reliable records:")

    print(
        reliable_df[nutrition_columns]
        .isnull()
        .sum()
    )

    # Step 6: Save reliable records separately
    reliable_path = (
        PROCESSED_DIR / f"{filename}_reliable.csv"
    )

    reliable_df.to_csv(reliable_path, index=False)

    print("\nSaved:", cleaned_path.name)
    print("Saved:", reliable_path.name)

    print("\nFinal reliable dataset shape:")
    print(reliable_df.shape)

print("\nDietary data cleaning completed!")
