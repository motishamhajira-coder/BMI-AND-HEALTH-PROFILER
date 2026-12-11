import pandas as pd
import numpy as np
from pathlib import Path

# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"

FILE_PATH = RAW_DIR / "DBQ_L.xpt"


# --------------------------------------------------
# 2. LOAD DATASET
# --------------------------------------------------

print("\n========== LOADING DATASET ==========\n")

df = pd.read_sas(
    FILE_PATH,
    format="xport",
    encoding="utf-8"
)

print("Dataset loaded successfully!")


# --------------------------------------------------
# 3. BASIC INFORMATION
# --------------------------------------------------

print("\n========== BASIC INFORMATION ==========\n")

print("Dataset shape:", df.shape)

print("\nFirst 5 rows:")
print(df.head())

print("\nColumn names:")
print(df.columns.tolist())

print("\nData types:")
print(df.dtypes)


# --------------------------------------------------
# 4. MISSING VALUES
# --------------------------------------------------

print("\n========== MISSING VALUES ==========\n")

missing = pd.DataFrame({
    "Missing_Count": df.isnull().sum(),
    "Missing_Percentage": (
        df.isnull().sum() / len(df) * 100
    ).round(2)
})

print(missing)


# --------------------------------------------------
# 5. UNIQUE VALUES IN EACH COLUMN
# --------------------------------------------------

print("\n========== UNIQUE VALUE COUNTS ==========\n")

for col in df.columns:

    print(f"\nColumn: {col}")

    print("Unique values:", df[col].nunique(dropna=True))

    print("Sample values:")
    print(df[col].dropna().unique()[:20])


# --------------------------------------------------
# 6. FREQUENCY DISTRIBUTIONS
# --------------------------------------------------

print("\n========== FREQUENCY DISTRIBUTIONS ==========\n")

for col in df.columns:

    print(f"\nColumn: {col}")

    print(df[col].value_counts(dropna=False).head(20))


# --------------------------------------------------
# 7. CHECK PARTICIPANT IDs
# --------------------------------------------------

print("\n========== PARTICIPANT ID CHECK ==========\n")

print("Missing SEQN:", df["SEQN"].isnull().sum())

print("Duplicate SEQN:", df["SEQN"].duplicated().sum())


# --------------------------------------------------
# 8. CHECK SAS SPECIAL MISSING VALUES
# --------------------------------------------------

print("\n========== SAS SPECIAL VALUE CHECK ==========\n")

for col in df.select_dtypes(include="number").columns:

    special_values = df.loc[
        df[col].abs() < 1e-70,
        col
    ]

    if not special_values.empty:

        print(
            f"{col}: {len(special_values)} "
            "possible SAS special missing values"
        )


# --------------------------------------------------
# 9. FINAL SUMMARY
# --------------------------------------------------

print("\n========== INSPECTION COMPLETED ==========\n")

print("Total participants:", len(df))

print("Total columns:", len(df.columns))

print("Duplicate participants:", df["SEQN"].duplicated().sum())