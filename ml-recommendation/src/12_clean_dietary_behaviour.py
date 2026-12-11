import pandas as pd
import numpy as np
from pathlib import Path

# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

FILE_PATH = RAW_DIR / "DBQ_L.xpt"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. LOAD DATASET
# --------------------------------------------------

print("\n========== LOADING DATASET ==========\n")

df = pd.read_sas(
    FILE_PATH,
    format="xport",
    encoding="utf-8"
)

print("Original shape:", df.shape)


# --------------------------------------------------
# 3. SELECT RELEVANT COLUMNS
# --------------------------------------------------

print("\n========== SELECTING RELEVANT COLUMNS ==========\n")

selected_columns = [
    "SEQN",
    "DBQ301",
    "DBQ330",
    "DBQ930",
    "DBQ935",
    "DBQ940",
    "DBQ945"
]

df = df[selected_columns].copy()

print("Selected columns:")
print(df.columns.tolist())

print("Shape after selection:", df.shape)


# --------------------------------------------------
# 4. HANDLE SAS SPECIAL MISSING VALUES
# --------------------------------------------------

print("\n========== HANDLING SAS SPECIAL VALUES ==========\n")

numeric_columns = df.select_dtypes(include="number").columns

for col in numeric_columns:

    df[col] = df[col].mask(
        df[col].abs() < 1e-70,
        np.nan
    )

print("SAS special missing values handled.")


# --------------------------------------------------
# 5. HANDLE REFUSED / DON'T KNOW RESPONSES
# --------------------------------------------------

print("\n========== CLEANING RESPONSE CODES ==========\n")

# These questions use:
# 1 = Yes
# 2 = No
# 7 = Refused
# 9 = Don't know

response_columns = [
    "DBQ301",
    "DBQ330",
    "DBQ930",
    "DBQ935",
    "DBQ940",
    "DBQ945"
]

for col in response_columns:

    df[col] = df[col].replace({
        7: np.nan,
        9: np.nan
    })


# --------------------------------------------------
# 6. CHECK DUPLICATE PARTICIPANTS
# --------------------------------------------------

print("\n========== CHECKING DUPLICATES ==========\n")

print("Missing SEQN:", df["SEQN"].isnull().sum())

print("Duplicate SEQN:", df["SEQN"].duplicated().sum())

df = df.dropna(subset=["SEQN"])

df = df.drop_duplicates(subset=["SEQN"])


# --------------------------------------------------
# 7. VALIDATE RESPONSE VALUES
# --------------------------------------------------

print("\n========== VALIDATING RESPONSES ==========\n")

for col in response_columns:

    invalid_values = df.loc[
        ~df[col].isin([1, 2]) & df[col].notna(),
        col
    ]

    print(f"{col} invalid values:", len(invalid_values))


# --------------------------------------------------
# 8. FINAL MISSING VALUE REPORT
# --------------------------------------------------

print("\n========== MISSING VALUE REPORT ==========\n")

missing_report = pd.DataFrame({
    "Missing_Count": df.isnull().sum(),
    "Missing_Percentage": (
        df.isnull().mean() * 100
    ).round(2)
})

print(missing_report)


# --------------------------------------------------
# 9. RESPONSE DISTRIBUTIONS
# --------------------------------------------------

print("\n========== RESPONSE DISTRIBUTIONS ==========\n")

for col in response_columns:

    print(f"\n{col}:")

    print(df[col].value_counts(dropna=False))


# --------------------------------------------------
# 10. SAVE CLEANED DATASET
# --------------------------------------------------

OUTPUT_PATH = PROCESSED_DIR / "Dietary_behaviour_cleaned.csv"

df.to_csv(OUTPUT_PATH, index=False)

print("\n========== CLEANING COMPLETED ==========\n")

print("Final shape:", df.shape)

print("Saved to:", OUTPUT_PATH)