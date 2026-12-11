import pandas as pd
import numpy as np
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"

files = {
    "DR1TOT_L": "DR1DRSTZ",
    "DR2TOT_L": "DR2DRSTZ"
}

for filename, status_column in files.items():

    path = DATA_DIR / f"{filename}.xpt"

    df = pd.read_sas(
        path,
        format="xport",
        encoding="infer"
    )

    print("\n" + "=" * 50)
    print("DATASET:", filename)
    print("=" * 50)

    # 1. Check dietary recall status

    print("\nDietary Recall Status:")

    print(
        df[status_column]
        .value_counts(dropna=False)
        .sort_index()
    )

    # 2. Check important nutritional variables

    nutrition_columns = [
        col for col in df.columns
        if col.endswith(("TKCAL", "TPROT", "TCARB",
                         "TTFAT", "TFIBE"))
    ]

    print("\nNutritional Variables:")

    print(
        df[nutrition_columns]
        .isnull()
        .sum()
    )

    # 3. Check nutritional data availability
    # according to recall status

    print("\nNutrition Availability by Status:")

    print(
        df.groupby(status_column)[nutrition_columns]
        .count()
    )

    # 4. Detect extremely small numeric values

    numeric_df = df.select_dtypes(include="number")

    tiny_values = (
        numeric_df.ne(0) &
        numeric_df.abs().lt(1e-70)
    )

    print("\nExtremely Small Numeric Values:")

    print(tiny_values.sum().sum())

    print(
        numeric_df.where(tiny_values)
        .stack()
        .value_counts()
        .head()
    )