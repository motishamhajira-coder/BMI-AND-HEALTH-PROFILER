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
# 2. STAGE 8: SLEEP DATA CLEANING
# ==================================================

print("=" * 60)
print("STAGE 8: SLEEP DATA CLEANING")
print("=" * 60)


# ==================================================
# STEP 1: LOAD DATASET
# ==================================================

FILE_PATH = RAW_DIR / "SLQ_L.xpt"

sleep = pd.read_sas(
    FILE_PATH,
    format="xport",
    encoding="utf-8"
)

print("\nOriginal Sleep Dataset Shape:")
print(sleep.shape)

print("\nFirst 5 Rows:")
print(sleep.head())


# ==================================================
# STEP 2: INITIAL DATA INSPECTION
# ==================================================

print("\nDataset Information:")
sleep.info()

print("\nMissing Values Before Cleaning:")
print(sleep.isnull().sum())

print("\nMissing Value Percentages:")
print(
    (sleep.isnull().sum() / len(sleep) * 100).round(2)
)

print("\nDuplicate SEQN IDs:")
print(sleep["SEQN"].duplicated().sum())


# ==================================================
# STEP 3: CLEAN STRING VALUES
# ==================================================

# Decode byte columns and remove unnecessary spaces.

for col in sleep.select_dtypes(
    include=["object"]
).columns:

    sleep[col] = sleep[col].apply(
        lambda x: x.decode("utf-8").strip()
        if isinstance(x, bytes)
        else x.strip()
        if isinstance(x, str)
        else x
    )


# Replace blank strings containing only whitespace
# with NaN.

sleep = sleep.replace(
    r"^\s*$",
    np.nan,
    regex=True
)


# ==================================================
# STEP 4: HANDLE SPECIAL SAS MISSING VALUES
# ==================================================

numeric_cols = sleep.select_dtypes(
    include=[np.number]
).columns

for col in numeric_cols:

    sleep[col] = sleep[col].mask(
        sleep[col].abs() < 1e-70
    )


# ==================================================
# STEP 5: HANDLE REFUSED AND DON'T KNOW RESPONSES
# ==================================================

# The following variables represent reported sleep
# and wake times in HH:MM format.
#
# 77777 = Refused
# 99999 = Don't know

time_columns = [
    "SLQ300",
    "SLQ310",
    "SLQ320",
    "SLQ330"
]

for col in time_columns:

    sleep[col] = sleep[col].replace(
        ["77777", "99999"],
        np.nan
    )


# ==================================================
# STEP 6: CONVERT SLEEP DURATION TO NUMERIC
# ==================================================

duration_columns = [
    "SLD012",
    "SLD013"
]

for col in duration_columns:

    sleep[col] = pd.to_numeric(
        sleep[col],
        errors="coerce"
    )


# SLD012 = Sleep hours on weekdays/workdays.
# SLD013 = Sleep hours on weekends/non-workdays.


# ==================================================
# STEP 7: VALIDATE SLEEP DURATION
# ==================================================

# NHANES derived sleep values:
#
# 2  = Less than 3 hours.
# 3–13.5 = Reported sleep duration.
# 14 = 14 hours or more.
#
# Therefore, valid coded values are between 2 and 14.

for col in duration_columns:

    sleep.loc[
        (sleep[col] < 2) |
        (sleep[col] > 14),
        col
    ] = np.nan


# ==================================================
# STEP 8: REMOVE DUPLICATE OR INVALID PARTICIPANT IDs
# ==================================================

sleep = sleep.drop_duplicates(
    subset="SEQN"
)

sleep = sleep.dropna(
    subset=["SEQN"]
)

print("\nDataset Shape After Initial Cleaning:")
print(sleep.shape)


# ==================================================
# STEP 9: CREATE AVERAGE DAILY SLEEP FEATURE
# ==================================================

# Weighted average:
#
# 5 weekdays + 2 weekend days.
#
# Average sleep =
# ((Weekday sleep * 5) + (Weekend sleep * 2)) / 7

sleep["Average_Sleep_Hours"] = (
    (sleep["SLD012"] * 5) +
    (sleep["SLD013"] * 2)
) / 7


# ==================================================
# STEP 10: IDENTIFY CENSORED SLEEP VALUES
# ==================================================

# Important:
#
# Value 2 means less than 3 hours.
# Value 14 means 14 hours or more.
#
# These are boundary-coded values, not exact durations.
# Create a flag so these records can be treated carefully
# during later statistical analysis.

# ==================================================
# STEP 10: IDENTIFY CENSORED SLEEP VALUES
# ==================================================

# Use Pandas nullable BooleanDtype.
# It supports True, False and <NA>.

sleep["Sleep_Estimate_Contains_Censored_Value"] = pd.Series(
    pd.NA,
    index=sleep.index,
    dtype="boolean"
)

# True if either sleep measurement is boundary-coded.

censored = (
    sleep["SLD012"].isin([2, 14]) |
    sleep["SLD013"].isin([2, 14])
)

sleep.loc[
    censored,
    "Sleep_Estimate_Contains_Censored_Value"
] = True

# False if at least one measurement is available
# and neither measurement is boundary-coded.

has_sleep_data = (
    sleep["SLD012"].notna() |
    sleep["SLD013"].notna()
)

sleep.loc[
    has_sleep_data & ~censored,
    "Sleep_Estimate_Contains_Censored_Value"
] = False


# ==================================================
# STEP 11: CREATE SLEEP DURATION CATEGORY
# ==================================================

def classify_sleep(hours):

    if pd.isna(hours):
        return np.nan

    elif hours < 7:
        return "Short Sleep"

    elif hours <= 9:
        return "7-9 Hours"

    else:
        return "Long Sleep"


sleep["Sleep_Category"] = (
    sleep["Average_Sleep_Hours"].apply(
        classify_sleep
    )
)


# ==================================================
# STEP 12: FINAL DATASET VERIFICATION
# ==================================================

print("\n" + "=" * 60)
print("FINAL SLEEP DATASET VERIFICATION")
print("=" * 60)

print("\nFinal Dataset Shape:")
print(sleep.shape)


print("\nFirst 5 Rows:")
print(sleep.head())


print("\nMissing Values After Cleaning:")
print(sleep.isnull().sum())


print("\nMissing Value Percentages:")
print(
    (sleep.isnull().sum() / len(sleep) * 100).round(2)
)


print("\nDuplicate SEQN IDs:")
print(sleep["SEQN"].duplicated().sum())


# Sleep category distribution.

print("\nSleep Category Distribution:")

print(
    sleep["Sleep_Category"].value_counts(
        dropna=False
    )
)


# Sleep statistics.

print("\nAverage Sleep Hours Statistics:")

print(
    sleep["Average_Sleep_Hours"].describe()
)


# Check censored values.

print("\nCensored Sleep Records:")

print(
    sleep["Sleep_Estimate_Contains_Censored_Value"].value_counts(
        dropna=False
    )
)


# Check special SAS missing values.

print("\nSpecial SAS Missing Values Remaining:")

for col in sleep.select_dtypes(
    include=[np.number]
).columns:

    count = (
        sleep[col].abs() < 1e-70
    ).sum()

    if count > 0:
        print(col, count)


print("\nFinal Columns:")
print(sleep.columns.tolist())


# ==================================================
# STEP 13: SAVE CLEANED DATASET
# ==================================================

OUTPUT_PATH = (
    PROCESSED_DIR /
    "Sleep_cleaned.csv"
)

sleep.to_csv(
    OUTPUT_PATH,
    index=False
)

print("\nCleaned Sleep Dataset Saved Successfully!")

print("Saved Location:", OUTPUT_PATH)

print("\n" + "=" * 60)
print("STAGE 8 EXECUTION COMPLETED!")
print("=" * 60)