import pandas as pd
import numpy as np
from pathlib import Path


# ==================================================
# 1. PROJECT DIRECTORIES
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


# ==================================================
# 2. STAGE 7: PHYSICAL ACTIVITY DATA CLEANING
# ==================================================

print("=" * 60)
print("STAGE 7: PHYSICAL ACTIVITY DATA CLEANING")
print("=" * 60)


# ==================================================
# STEP 1: LOAD DATASET
# ==================================================

paq = pd.read_sas(
    RAW_DIR / "PAQ_L.xpt",
    format="xport",
    encoding="utf-8"
)

print("\nOriginal Dataset Shape:", paq.shape)

print("\nFirst 5 Rows:")
print(paq.head())


# ==================================================
# STEP 2: INITIAL DATA INSPECTION
# ==================================================

print("\nDataset Information:")
paq.info()

print("\nMissing Values Before Cleaning:")
print(paq.isnull().sum())

print("\nMissing Value Percentages:")
print(
    (paq.isnull().sum() / len(paq) * 100).round(2)
)

print("\nDuplicate SEQN Values:")
print(paq["SEQN"].duplicated().sum())


# ==================================================
# STEP 3: HANDLE SPECIAL SAS MISSING VALUES
# ==================================================

# Replace extremely small SAS numeric missing values
# with NumPy NaN.

numeric_cols = paq.select_dtypes(
    include=[np.number]
).columns

for col in numeric_cols:

    paq[col] = paq[col].mask(
        paq[col].abs() < 1e-70
    )


# Decode byte columns if present.

for col in ["PAD790U", "PAD810U"]:

    if col in paq.columns:

        paq[col] = paq[col].apply(
            lambda x: x.decode("utf-8").strip()
            if isinstance(x, bytes)
            else x
        )


# ==================================================
# STEP 4: HANDLE REFUSED AND DON'T KNOW RESPONSES
# ==================================================

# According to the NHANES PAQ codebook:
# 7777 = Refused
# 9999 = Don't know

response_columns = [
    "PAD790Q",
    "PAD800",
    "PAD810Q",
    "PAD820",
    "PAD680"
]

for col in response_columns:

    paq[col] = paq[col].replace(
        [7777, 9999],
        np.nan
    )


# ==================================================
# STEP 5: HANDLE INVALID VALUES
# ==================================================

# PAD790Q:
# Frequency of moderate leisure-time physical activity.
# Valid range: 0 to 180.

paq.loc[
    (paq["PAD790Q"] < 0) |
    (paq["PAD790Q"] > 180),
    "PAD790Q"
] = np.nan


# PAD810Q:
# Frequency of vigorous leisure-time physical activity.
# Valid range: 0 to 200.

paq.loc[
    (paq["PAD810Q"] < 0) |
    (paq["PAD810Q"] > 200),
    "PAD810Q"
] = np.nan


# PAD800:
# Minutes of moderate leisure-time physical activity.
# Valid range: 1 to 720.

paq.loc[
    (paq["PAD800"] < 1) |
    (paq["PAD800"] > 720),
    "PAD800"
] = np.nan


# PAD820:
# Minutes of vigorous leisure-time physical activity.
# Valid range: 1 to 900.

paq.loc[
    (paq["PAD820"] < 1) |
    (paq["PAD820"] > 900),
    "PAD820"
] = np.nan


# PAD680:
# Minutes spent sitting on a typical day.
# Valid range: 0 to 1380.

paq.loc[
    (paq["PAD680"] < 0) |
    (paq["PAD680"] > 1380),
    "PAD680"
] = np.nan


# ==================================================
# STEP 6: REMOVE INVALID PARTICIPANT IDs
# ==================================================

# Remove duplicate participant IDs.

paq = paq.drop_duplicates(
    subset="SEQN"
)

# Remove rows without participant IDs.

paq = paq.dropna(
    subset=["SEQN"]
)

print("\nDataset Shape After Initial Cleaning:")
print(paq.shape)

print("\nMissing Values After Initial Cleaning:")
print(paq.isnull().sum())


# ==================================================
# STEP 7: CONVERT FREQUENCY INTO WEEKLY VALUES
# ==================================================

def convert_to_weekly(row, frequency_col, unit_col):

    frequency = row[frequency_col]
    unit = row[unit_col]

    if pd.isna(frequency):
        return np.nan

    # If the participant reports zero activity,
    # weekly frequency is zero.

    if frequency == 0:
        return 0

    if pd.isna(unit):
        return np.nan

    if unit == "D":
        return frequency * 7

    elif unit == "W":
        return frequency

    elif unit == "M":
        return frequency / 4.345

    elif unit == "Y":
        return frequency / 52

    else:
        return np.nan


# Moderate activity frequency per week.

paq["Moderate_Activity_Weekly"] = paq.apply(
    lambda row: convert_to_weekly(
        row,
        "PAD790Q",
        "PAD790U"
    ),
    axis=1
)


# Vigorous activity frequency per week.

paq["Vigorous_Activity_Weekly"] = paq.apply(
    lambda row: convert_to_weekly(
        row,
        "PAD810Q",
        "PAD810U"
    ),
    axis=1
)


# ==================================================
# STEP 8: CALCULATE WEEKLY ACTIVITY DURATION
# ==================================================

# Calculate moderate activity minutes per week.

paq["Moderate_Activity_Minutes_Weekly"] = (
    paq["Moderate_Activity_Weekly"] *
    paq["PAD800"]
)

# If frequency is zero, total activity minutes are zero,
# even if duration is missing because of questionnaire skips.

paq.loc[
    paq["Moderate_Activity_Weekly"] == 0,
    "Moderate_Activity_Minutes_Weekly"
] = 0


# Calculate vigorous activity minutes per week.

paq["Vigorous_Activity_Minutes_Weekly"] = (
    paq["Vigorous_Activity_Weekly"] *
    paq["PAD820"]
)

paq.loc[
    paq["Vigorous_Activity_Weekly"] == 0,
    "Vigorous_Activity_Minutes_Weekly"
] = 0


# Calculate total leisure-time physical activity minutes.

paq["Total_Activity_Minutes_Weekly"] = (
    paq["Moderate_Activity_Minutes_Weekly"] +
    paq["Vigorous_Activity_Minutes_Weekly"]
)


# ==================================================
# STEP 9: CREATE SEDENTARY TIME CATEGORY
# ==================================================

def sedentary_category(minutes):

    if pd.isna(minutes):
        return np.nan

    elif minutes < 240:
        return "Low"

    elif minutes <= 480:
        return "Moderate"

    else:
        return "High"


paq["Sedentary_Category"] = paq["PAD680"].apply(
    sedentary_category
)


# ==================================================
# STEP 10: FINAL DATASET VERIFICATION
# ==================================================

print("\n" + "=" * 60)
print("FINAL PHYSICAL ACTIVITY DATASET VERIFICATION")
print("=" * 60)

print("\nFinal Dataset Shape:")
print(paq.shape)

print("\nFirst 5 Rows:")
print(paq.head())

print("\nMissing Values:")
print(paq.isnull().sum())

print("\nMissing Value Percentages:")
print(
    (paq.isnull().sum() / len(paq) * 100).round(2)
)

print("\nDuplicate SEQN Values:")
print(paq["SEQN"].duplicated().sum())


# Check whether special SAS missing values remain.

print("\nSpecial SAS Missing Values Remaining:")

for col in paq.select_dtypes(
    include=[np.number]
).columns:

    count = (
        paq[col].abs() < 1e-70
    ).sum()

    if count > 0:
        print(col, count)


# Display activity category distribution.

print("\nSedentary Category Distribution:")

print(
    paq["Sedentary_Category"].value_counts(
        dropna=False
    )
)


# Display descriptive statistics.

print("\nPhysical Activity Statistics:")

print(
    paq[
        [
            "Moderate_Activity_Minutes_Weekly",
            "Vigorous_Activity_Minutes_Weekly",
            "Total_Activity_Minutes_Weekly",
            "PAD680"
        ]
    ].describe()
)


print("\nFinal Columns:")
print(paq.columns.tolist())


# ==================================================
# STEP 11: SAVE CLEANED DATASET
# ==================================================

output_path = (
    PROCESSED_DIR /
    "Physical_activity_cleaned.csv"
)

paq.to_csv(
    output_path,
    index=False
)

print("\nCleaned Physical Activity Dataset Saved Successfully!")

print("Saved Location:", output_path)

print("\n" + "=" * 60)
print("STAGE 7 EXECUTION COMPLETED!")
print("=" * 60)