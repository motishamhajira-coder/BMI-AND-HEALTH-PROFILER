import pandas as pd
import numpy as np
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# SAS missing value
SAS_MISSING = 5.397605e-79

# Load datasets
demo = pd.read_sas(
    RAW_DIR / "DEMO_L.xpt",
    format="xport"
)

bmx = pd.read_sas(
    RAW_DIR / "BMX_L.xpt",
    format="xport"
)

# Convert SAS missing values
demo = demo.replace(SAS_MISSING, np.nan)
bmx = bmx.replace(SAS_MISSING, np.nan)

print("Original DEMO shape:", demo.shape)
print("Original BMX shape:", bmx.shape)

# Select relevant demographic columns
demo_columns = [
    "SEQN",
    "RIDAGEYR",
    "RIAGENDR"
]

# Select relevant body measurement columns
bmx_columns = [
    "SEQN",
    "BMXWT",
    "BMXHT",
    "BMXBMI"   
]

demo = demo[demo_columns].copy()
bmx = bmx[bmx_columns].copy()

# Check duplicate participant IDs
print("\nDuplicate DEMO IDs:", demo["SEQN"].duplicated().sum())
print("Duplicate BMX IDs:", bmx["SEQN"].duplicated().sum())

# Merge using participant ID
merged = pd.merge(
    demo,
    bmx,
    on="SEQN",
    how="left",
    validate="one_to_one"
)

print("\nMerged dataset shape:", merged.shape)

# Filter adults aged 20 and above
adults = merged[
    merged["RIDAGEYR"] >= 20
]
# Remove participants with missing body measurements
bmi_data = adults.dropna(
    subset=["BMXWT", "BMXHT", "BMXBMI"]
).copy()

print("Original dataset:", adults.shape)
print("Dataset with complete BMI measurements:", bmi_data.shape)

print("\nMissing values after filtering:")
print(bmi_data.isnull().sum())

print("\nAdult participants:", len(adults))

# Check missing values
print("\nMissing values:")
print(adults.isnull().sum())

# Check body measurement statistics
print("\nBody measurement statistics:")
print(
    adults[
        ["BMXWT", "BMXHT", "BMXBMI"]
    ].describe()
)

# Save adult dataset
output_path = (
    PROCESSED_DIR / "DEMO_BMX_adults.csv"
)

adults.to_csv(output_path, index=False)

print("\nSaved:", output_path)
print("Final shape:", adults.shape)

# Save dataset with complete BMI measurements
bmi_data.to_csv(
    "../data/processed/DEMO_BMX_adults_complete.csv",
    index=False
)

print("\nCleaned BMI dataset saved successfully!")