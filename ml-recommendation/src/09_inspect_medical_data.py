import pandas as pd
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"

# Dataset path
FILE_PATH = RAW_DIR / "MCQ_L.xpt"

# Load dataset
medical = pd.read_sas(
    FILE_PATH,
    format="xport",
    encoding="utf-8"
)

# Dataset overview
print("\nMedical Dataset Shape:")
print(medical.shape)

print("\nFirst 5 Rows:")
print(medical.head())

print("\nDataset Information:")
medical.info()

# Missing value analysis
print("\nMissing Values:")
print(medical.isnull().sum())

print("\nMissing Value Percentages:")
print((medical.isnull().mean() * 100).round(2))

# Duplicate participant IDs
print("\nDuplicate SEQN IDs:")
print(medical["SEQN"].duplicated().sum())

# Column names
print("\nAll Columns:")
print(medical.columns.tolist())

# Unique values in each column
print("\nUnique Values:")
for col in medical.columns:
    print(f"\n{col}:")
    print(medical[col].value_counts(dropna=False).head(15))
