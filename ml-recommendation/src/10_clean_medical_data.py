import pandas as pd
import numpy as np
from pathlib import Path

# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

MEDICAL_FILE = RAW_DIR / "MCQ_L.xpt"

# Use the adult demographic dataset (age 20+)
DEMO_FILE = PROCESSED_DIR / "DEMO_BMX_adults.csv"


# --------------------------------------------------
# 2. LOAD DATASETS
# --------------------------------------------------

medical = pd.read_sas(
    MEDICAL_FILE,
    format="xport",
    encoding="utf-8"
)

demographic = pd.read_csv(DEMO_FILE)

print("\nOriginal Medical Dataset:", medical.shape)
print("Demographic Dataset:", demographic.shape)


# --------------------------------------------------
# 3. IDENTIFY ELIGIBLE PARTICIPANTS
# --------------------------------------------------

# Use demographics only to identify participants aged 20+
demographic["RIDAGEYR"] = pd.to_numeric(
    demographic["RIDAGEYR"],
    errors="coerce"
)

eligible_ids = demographic.loc[
    demographic["RIDAGEYR"] >= 20,
    "SEQN"
].dropna().unique()

print("\nNumber of eligible participants:", len(eligible_ids))


# --------------------------------------------------
# 4. FILTER MEDICAL DATA USING PARTICIPANT IDs
# --------------------------------------------------

medical = medical[
    medical["SEQN"].isin(eligible_ids)
].copy()

print("\nMedical Dataset After Age Filtering:", medical.shape)


# --------------------------------------------------
# 5. HANDLE SAS SPECIAL MISSING VALUES
# --------------------------------------------------

medical.replace(
    5.397605e-79,
    np.nan,
    inplace=True
)


# --------------------------------------------------
# 6. REMOVE VARIABLES SPECIFICALLY FOR UNDER-20S
# --------------------------------------------------

# MCQ149: Menstrual cycle question for females aged 8-11

if "MCQ149" in medical.columns:
    medical = medical.drop(columns=["MCQ149"])

print("\nMCQ149 removed successfully.")


# --------------------------------------------------
# 7. CONVERT MEDICAL COLUMNS TO NUMERIC
# --------------------------------------------------

for col in medical.columns:

    if col != "SEQN":

        medical[col] = pd.to_numeric(
            medical[col],
            errors="coerce"
        )


# --------------------------------------------------
# 8. HANDLE REFUSED AND DON'T KNOW RESPONSES
# --------------------------------------------------

# Yes/No variables:
# 7 = Refused
# 9 = Don't know

yes_no_columns = [
    "MCQ010",
    "MCQ035",
    "MCQ040",
    "MCQ050",
    "MCQ053",
    "MCQ160A",
    "MCQ160B",
    "MCQ160C",
    "MCQ160D",
    "MCQ160E",
    "MCQ160F",
    "MCQ160L",
    "MCQ160M",
    "MCQ160P",
    "MCQ170L",
    "MCQ170M",
    "MCQ220",
    "MCQ500",
    "MCQ550",
    "MCQ560",
    "AGQ030",
    "OSQ230"
]

for col in yes_no_columns:

    if col in medical.columns:

        medical[col] = medical[col].replace(
            [7, 9],
            np.nan
        )


# --------------------------------------------------
# 9. CLEAN ARTHRITIS TYPE
# --------------------------------------------------

# MCQ195:
# 7 = Refused
# 9 = Don't know

if "MCQ195" in medical.columns:

    medical["MCQ195"] = medical["MCQ195"].replace(
        [7, 9],
        np.nan
    )


# --------------------------------------------------
# 10. CLEAN LIVER CONDITION TYPE
# --------------------------------------------------

# MCQ510A:
# 77 = Refused
# 99 = Don't know

if "MCQ510A" in medical.columns:

    medical["MCQ510A"] = medical["MCQ510A"].replace(
        [77, 99],
        np.nan
    )


# --------------------------------------------------
# 11. CLEAN CANCER TYPE VARIABLES
# --------------------------------------------------

cancer_columns = [
    "MCQ230A",
    "MCQ230B",
    "MCQ230C",
    "MCQ230D"
]

for col in cancer_columns:

    if col in medical.columns:

        medical[col] = medical[col].replace(
            [77, 99],
            np.nan
        )

# Valid response codes such as 66 are preserved.


# --------------------------------------------------
# 12. REMOVE DUPLICATE PARTICIPANT IDs
# --------------------------------------------------

medical = medical.drop_duplicates(
    subset="SEQN"
)

medical = medical.dropna(
    subset=["SEQN"]
)

print("\nDuplicate IDs:", medical["SEQN"].duplicated().sum())

# --------------------------------------------------
# 13. REMOVE IRRELEVANT UNDER-20 VARIABLES
# --------------------------------------------------

columns_to_remove = [
    "MCQ500",
    "MCQ510A",
    "MCQ510B",
    "MCQ510C",
    "MCQ510D",
    "MCQ510E",
    "MCQ510F"
]

medical = medical.drop(
    columns=columns_to_remove,
    errors="ignore"
)

print("\nRemoved under-20-specific medical variables.")
# --------------------------------------------------
# 13. CREATE MEDICAL CONDITION FEATURES
# --------------------------------------------------

# --------------------------------------------------
# 13. CREATE MEDICAL CONDITION FEATURES
# --------------------------------------------------

condition_columns = [
    "MCQ160A",
    "MCQ160B",
    "MCQ160C",
    "MCQ160D",
    "MCQ160E",
    "MCQ160F",
    "MCQ160L",
    "MCQ160M",
    "MCQ160P"
]

# Keep only columns that exist
condition_columns = [
    col for col in condition_columns
    if col in medical.columns
]

# Remove old feature columns if they already exist
medical = medical.drop(
    columns=[
        "Reported_Condition_Count",
        "Reported_Ever_Condition_Count",
        "Available_Condition_Responses"
    ],
    errors="ignore"
)

# Count reported medical conditions
medical["Reported_Ever_Condition_Count"] = (
    medical[condition_columns] == 1
).sum(axis=1)

# Count valid Yes/No responses
medical["Available_Condition_Responses"] = (
    medical[condition_columns].isin([1, 2])
).sum(axis=1)

# Mark condition count as missing if no valid responses exist
medical.loc[
    medical["Available_Condition_Responses"] == 0,
    "Reported_Ever_Condition_Count"
] = np.nan


# --------------------------------------------------
# 14. FINAL VALIDATION
# --------------------------------------------------

print("\nFinal Medical Dataset Shape:")
print(medical.shape)

print("\nMissing Values:")
print(medical.isnull().sum())

print("\nMissing Value Percentages:")
print(
    (medical.isnull().mean() * 100).round(2)
)

print("\nDuplicate SEQN IDs:")
print(medical["SEQN"].duplicated().sum())

print("\nMCQ195 Values:")
if "MCQ195" in medical.columns:
    print(medical["MCQ195"].value_counts(dropna=False))

print("\nAGQ030 Values:")
if "AGQ030" in medical.columns:
    print(medical["AGQ030"].value_counts(dropna=False))

print("\nOSQ230 Values:")
if "OSQ230" in medical.columns:
    print(medical["OSQ230"].value_counts(dropna=False))

print("\nMedical Condition Count Distribution:")
print(
    medical["Reported_Ever_Condition_Count"]
    .value_counts(dropna=False)
    .sort_index()
)

print("\nFinal Dataset Preview:")
print(medical.head())


# --------------------------------------------------
# 15. SAVE CLEANED DATASET
# --------------------------------------------------

OUTPUT_PATH = PROCESSED_DIR / "Medical_cleaned.csv"

medical.to_csv(
    OUTPUT_PATH,
    index=False
)

print("\nMedical Dataset Cleaned Successfully!")

print("\nSaved Location:")
print(OUTPUT_PATH)