import pandas as pd
import numpy as np
from pathlib import Path

# Define paths
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"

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

for file in files:

    path = DATA_DIR / f"{file}.xpt"

    df = pd.read_sas(
        path,
        format="xport",
        encoding="infer"
    )

    print("\n" + "=" * 50)
    print("DATASET:", file)
    print("=" * 50)

    # Total missing values
    total_missing = df.isnull().sum().sum()

    print("Total rows:", len(df))
    print("Total columns:", len(df.columns))
    print("Total missing values:", total_missing)

    # Missing percentage
    missing_percentage = (
        df.isnull().mean() * 100
    ).round(2)

    missing_report = pd.DataFrame({
        "Missing Count": df.isnull().sum(),
        "Missing Percentage": missing_percentage
    })

    # Display columns containing missing values
    missing_report = missing_report[
        missing_report["Missing Count"] > 0
    ].sort_values(
        by="Missing Percentage",
        ascending=False
    )

    print("\nMissing Value Report:")
    print(missing_report.to_string())

    # Check special numeric values
    special_value = 5.397605e-79

    special_count = (
        df.select_dtypes(include="number")
        .eq(special_value)
        .sum()
        .sum()
    )

    print("\nSpecial numeric values:", special_count)