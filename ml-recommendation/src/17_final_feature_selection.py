"""
Stage 17: Final Feature Selection for Lifestyle-Based ML Recommendation
=====================================================================

Performs domain-driven, leakage-free final feature selection strictly on
`data/processed/corrected/Corrected_Training_dataset.csv` (never accessing
the testing split and never modifying original or corrected datasets).

Maps verified NHANES columns to the 14 requested user inputs, documents
unavailable/unreliable inputs, constructs in-memory 2-day average water
and calorie features from reliable Day 1/Day 2 recalls for audit without
modifying source files, and writes all Stage 17 deliverables to
`outputs/feature_selection/`.

Run from the `ml-recommendation` directory:
    python src/17_final_feature_selection.py
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd


# ==============================================================================
# 1. PROJECT PATHS & INPUTS (READ-ONLY)
# ==============================================================================

BASE_DIR = Path(__file__).resolve().parents[1]
CORR_DIR = BASE_DIR / "data" / "processed" / "corrected"
DQ_OUT_DIR = BASE_DIR / "outputs" / "data_quality"
DQC_OUT_DIR = BASE_DIR / "outputs" / "data_quality_correction"
OUT_DIR = BASE_DIR / "outputs" / "feature_selection"

TRAIN_PATH = CORR_DIR / "Corrected_Training_dataset.csv"
TEST_PATH = CORR_DIR / "Corrected_Testing_dataset.csv"
FEATURE_REPORT_PATH = CORR_DIR / "Feature_selection_report_corrected.csv"
HIGH_MISSING_PATH = DQ_OUT_DIR / "High_Missing_Column_Decisions.csv"
LOW_VAR_PATH = DQC_OUT_DIR / "Low_Variance_Column_Decisions.csv"

ADMIN_WEIGHT_COLS = {
    "WTDRD1", "WTDR2D", "DR1DRSTZ", "DR2DRSTZ", "DR1EXMER", "DR2EXMER",
    "DRABF", "DRDINT", "DR1DBIH", "DR2DBIH", "DR1DAY", "DR2DAY",
    "DR1LANG", "DR2LANG", "DR1MRESP", "DR2MRESP", "DR1HELP", "DR2HELP",
}

QUALITY_FLAG_COLS = {
    "Available_Condition_Responses",
    "Sleep_Estimate_Contains_Censored_Value",
}

# Verified selected features mapped to the 14 requested user inputs.
# Combined dietary features are evaluated in memory from reliable Day 1/Day 2 recalls.
SELECTED_FEATURE_SPECS = [
    {
        "Column_Name": "BMXWT",
        "Source_Columns": "BMXWT",
        "User_Input_Category": "Weight",
        "Feature_Description": "Weight (kg)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Direct NHANES body examination weight measurement (kg); directly satisfies "
            "the Weight user input without including derived BMXBMI."
        ),
    },
    {
        "Column_Name": "BMXHT",
        "Source_Columns": "BMXHT",
        "User_Input_Category": "Height",
        "Feature_Description": "Standing Height (cm)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Direct NHANES body examination standing height measurement (cm); directly "
            "satisfies the Height user input without including derived BMXBMI."
        ),
    },
    {
        "Column_Name": "RIDAGEYR",
        "Source_Columns": "RIDAGEYR",
        "User_Input_Category": "Age",
        "Feature_Description": "Age in years at screening (20-80, top-coded at 80)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Complete demographic age variable (0.00% missing); directly satisfies "
            "the Age user input."
        ),
    },
    {
        "Column_Name": "Average_Water_Intake_gm",
        "Source_Columns": "DR1_320Z, DR2_320Z",
        "User_Input_Category": "Water intake",
        "Feature_Description": (
            "Combined 2-day average plain water intake (gm/day) computed from "
            "available reliable recalls DR1_320Z and DR2_320Z"
        ),
        "Data_Type_Override": "float64",
        "Selection_Reason": (
            "DR1TWS/DR2TWS do not exist in NHANES 2021-2023 (DR1TOT_L/DR2TOT_L); "
            "DR1_320Z and DR2_320Z are the verified total plain water intake columns (gm). "
            "Averaging available reliable Day 1 and Day 2 recalls reduces single-day variance "
            "while eliminating Day 1/Day 2 duplication and preserving missingness (38.31%)."
        ),
    },
    {
        "Column_Name": "Average_Calorie_Intake_kcal",
        "Source_Columns": "DR1TKCAL, DR2TKCAL",
        "User_Input_Category": "Calorie intake",
        "Feature_Description": (
            "Combined 2-day average daily energy intake (kcal/day) computed from "
            "available reliable recalls DR1TKCAL and DR2TKCAL"
        ),
        "Data_Type_Override": "float64",
        "Selection_Reason": (
            "Averaging available reliable Day 1 (DR1TKCAL) and Day 2 (DR2TKCAL) calorie "
            "recalls captures habitual energy intake, avoids Day 1/Day 2 duplication, "
            "and preserves recall missingness (38.31%) without imputation."
        ),
    },
    {
        "Column_Name": "Average_Sleep_Hours",
        "Source_Columns": "Average_Sleep_Hours",
        "User_Input_Category": "Sleep",
        "Feature_Description": (
            "Weighted average daily sleep duration ((5*SLD012 + 2*SLD013) / 7 hours)"
        ),
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Pre-engineered weighted weekly sleep duration combining weekday (SLD012) "
            "and weekend (SLD013) sleep hours with low missingness (1.71%); avoids "
            "retaining redundant SLD012/SLD013, binned Sleep_Category, or raw clock times."
        ),
    },
    {
        "Column_Name": "PAD680",
        "Source_Columns": "PAD680",
        "User_Input_Category": "Activity level",
        "Feature_Description": "Minutes sedentary activity (typical day sitting minutes)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Low-missingness (1.02%) continuous measure of daily sedentary sitting time; "
            "complements moderate and vigorous activity volume to characterize overall "
            "activity level without binned Sedentary_Category redundancy."
        ),
    },
    {
        "Column_Name": "Moderate_Activity_Weekly",
        "Source_Columns": "Moderate_Activity_Weekly",
        "User_Input_Category": "Exercise frequency",
        "Feature_Description": (
            "Moderate leisure-time physical activity frequency (times/week)"
        ),
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Uniform weekly frequency derived from raw PAD790Q and unit PAD790U with "
            "genuine zeros restored in Stage 16 (0.66% missing); avoids raw mixed-unit "
            "ambiguity in PAD790Q and structural missingness in PAD790U."
        ),
    },
    {
        "Column_Name": "Vigorous_Activity_Weekly",
        "Source_Columns": "Vigorous_Activity_Weekly",
        "User_Input_Category": "Exercise frequency",
        "Feature_Description": (
            "Vigorous leisure-time physical activity frequency (times/week)"
        ),
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Uniform weekly frequency derived from raw PAD810Q and unit PAD810U with "
            "genuine zeros restored in Stage 16 (0.61% missing); avoids raw mixed-unit "
            "ambiguity in PAD810Q and structural missingness in PAD810U."
        ),
    },
    {
        "Column_Name": "Moderate_Activity_Minutes_Weekly",
        "Source_Columns": "Moderate_Activity_Minutes_Weekly",
        "User_Input_Category": "Exercise duration / Activity level",
        "Feature_Description": (
            "Total moderate leisure-time physical activity duration (minutes/week)"
        ),
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Directly captures weekly moderate exercise duration and intensity-specific "
            "activity level with genuine zeros restored (0.86% missing vs 22.27% in raw PAD800)."
        ),
    },
    {
        "Column_Name": "Vigorous_Activity_Minutes_Weekly",
        "Source_Columns": "Vigorous_Activity_Minutes_Weekly",
        "User_Input_Category": "Exercise duration / Activity level",
        "Feature_Description": (
            "Total vigorous leisure-time physical activity duration (minutes/week)"
        ),
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Directly captures weekly vigorous exercise duration and intensity-specific "
            "activity level with genuine zeros restored (0.78% missing vs 55.83% in raw PAD820)."
        ),
    },
    {
        "Column_Name": "MCQ010",
        "Source_Columns": "MCQ010",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Ever been told you have asthma (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable chronic respiratory condition indicator (0.13% missing, 18.10% Yes); "
            "not included in Reported_Ever_Condition_Count and relevant to exercise precautions."
        ),
    },
    {
        "Column_Name": "MCQ160A",
        "Source_Columns": "MCQ160A",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Doctor ever said you had arthritis (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable joint-condition indicator (0.19% missing, 32.53% Yes); essential for "
            "low-impact exercise recommendations without sparse MCQ195 subtype follow-up."
        ),
    },
    {
        "Column_Name": "MCQ160B",
        "Source_Columns": "MCQ160B",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Ever told had congestive heart failure (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable cardiovascular condition indicator (0.24% missing, 4.48% Yes); "
            "critical safety factor for exercise intensity and sodium/fluid guidance."
        ),
    },
    {
        "Column_Name": "MCQ160C",
        "Source_Columns": "MCQ160C",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Ever told you had coronary heart disease (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable cardiovascular condition indicator (0.48% missing, 5.42% Yes); "
            "guides safe physical activity and dietary fat/sodium recommendations."
        ),
    },
    {
        "Column_Name": "MCQ160D",
        "Source_Columns": "MCQ160D",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Ever told you had angina/angina pectoris (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable cardiovascular condition indicator (0.29% missing, 2.41% Yes); "
            "relevant to exertion precautions."
        ),
    },
    {
        "Column_Name": "MCQ160E",
        "Source_Columns": "MCQ160E",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Ever told you had heart attack (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable cardiovascular history indicator (0.10% missing, 4.39% Yes); "
            "relevant to cardiac-safe activity and nutrition recommendations."
        ),
    },
    {
        "Column_Name": "MCQ160F",
        "Source_Columns": "MCQ160F",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Ever told you had a stroke (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable cerebrovascular history indicator (0.29% missing, 4.94% Yes); "
            "important for safe mobility and lifestyle guidance."
        ),
    },
    {
        "Column_Name": "MCQ160L",
        "Source_Columns": "MCQ160L",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Ever told you had any liver condition (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable hepatic condition indicator (0.22% missing, 5.55% Yes); avoids "
            "excessively sparse MCQ170L follow-up (95.26% missing)."
        ),
    },
    {
        "Column_Name": "MCQ160M",
        "Source_Columns": "MCQ160M",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Ever told you had thyroid problem (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable endocrine/metabolic indicator (0.27% missing, 13.68% Yes); avoids "
            "excessively sparse MCQ170M follow-up (86.81% missing)."
        ),
    },
    {
        "Column_Name": "MCQ160P",
        "Source_Columns": "MCQ160P",
        "User_Input_Category": "Existing health conditions",
        "Feature_Description": "Ever told you had COPD, emphysema, ChB (1=Yes, 2=No)",
        "Data_Type_Override": None,
        "Selection_Reason": (
            "Reliable chronic pulmonary condition indicator (0.19% missing, 7.25% Yes); "
            "important for tailoring exertion intensity."
        ),
    },
]

UNAVAILABLE_INPUT_SPECS = [
    {
        "Requested_User_Input": "Steps",
        "Availability_Status": "Unavailable",
        "Explanation": (
            "No pedometer, accelerometer, or daily step-count variable exists in the "
            "NHANES 2021-2023 datasets integrated into Corrected_Training_dataset.csv "
            "(PAQ_L captures leisure-time activity frequency/duration and sitting time only). "
            "Do not substitute PA minutes or sitting time as steps."
        ),
    },
    {
        "Requested_User_Input": "Exercise type",
        "Availability_Status": "Unavailable",
        "Explanation": (
            "NHANES PAQ_L classifies leisure-time physical activity only by broad intensity "
            "(moderate vs vigorous) and sitting time (PAD680), without recording specific "
            "exercise modalities (e.g., walking, running, cycling, swimming, strength training)."
        ),
    },
    {
        "Requested_User_Input": "Dietary restrictions",
        "Availability_Status": "Unavailable / Unreliable",
        "Explanation": (
            "Specific special-diet indicators DRQSDT1-DRQSDT12 and DRQSDT91 have 94.91%-100.00% "
            "missingness and zero variance (affirmative-only skip-pattern coding) and are "
            "excluded from the initial ML feature set. DRQSDIET ('On special diet?') has 38.35% "
            "missingness and only indicates Yes/No status without identifying specific "
            "restrictions (e.g., vegetarian, vegan, gluten-free, halal)."
        ),
    },
    {
        "Requested_User_Input": "Food allergies",
        "Availability_Status": "Unavailable",
        "Explanation": (
            "No verified food-allergy column exists in NHANES 2021-2023 integrated files "
            "(DEMO_L, BMX_L, DR1TOT_L, DR2TOT_L, MCQ_L, PAQ_L, SLQ_L, DBQ_L). AGQ030 "
            "records hay fever/seasonal allergies, not food allergies, and must not be substituted."
        ),
    },
]


def sha256(path: Path) -> str:
    """Compute SHA-256 hex digest for file-integrity verification."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compute_in_memory_combined_features(train_df: pd.DataFrame) -> dict[str, pd.Series]:
    """
    Compute documented 2-day dietary averages in memory from reliable Day 1/Day 2 recalls
    without modifying Corrected_Training_dataset.csv.
    """
    return {
        "Average_Water_Intake_gm": train_df[["DR1_320Z", "DR2_320Z"]].mean(axis=1, skipna=True),
        "Average_Calorie_Intake_kcal": train_df[["DR1TKCAL", "DR2TKCAL"]].mean(axis=1, skipna=True),
    }


def classify_exclusion_reason(
    col: str,
    miss_pct: float,
    nuniq: int,
    high_missing_set: set[str],
    low_var_set: set[str],
    desc: str,
) -> str:
    """Return a clear, specific exclusion rationale for every non-selected column."""
    if col == "SEQN":
        return "Participant identifier (SEQN); excluded to prevent ID memorization/leakage."
    if col == "BMXBMI":
        return (
            "Derived BMI column (BMXWT / (BMXHT/100)^2); excluded per project rule not to "
            "include BMI unless explicitly justified."
        )
    if col in {"DR1_320Z", "DR2_320Z"}:
        return (
            "Single-day plain water recall replaced by documented 2-day combined feature "
            "Average_Water_Intake_gm to avoid Day 1/Day 2 duplication."
        )
    if col in {"DR1TKCAL", "DR2TKCAL"}:
        return (
            "Single-day calorie recall replaced by documented 2-day combined feature "
            "Average_Calorie_Intake_kcal to avoid Day 1/Day 2 duplication."
        )
    if col in {"DR1_330Z", "DR2_330Z", "DR1BWATZ", "DR2BWATZ"}:
        return (
            "Tap/bottled water subcomponent already summed into total plain water "
            "(DR1_320Z/DR2_320Z); excluded to avoid redundancy."
        )
    if col in {"DR1TWSZ", "DR2TWSZ"}:
        return (
            "Categorical tap water source code (not water intake volume); unrelated to "
            "quantitative water-intake user input."
        )
    if col in ADMIN_WEIGHT_COLS:
        return (
            "Survey weight or interview/administration metadata; not a user-level lifestyle input."
        )
    if col in QUALITY_FLAG_COLS:
        return (
            "Internal data-quality/completeness flag; useful for auditing rather than user input."
        )
    if col in high_missing_set:
        return (
            f"High-missingness column ({miss_pct:.2f}% missing, among the 56 >70% missing "
            "skip-pattern/sparse columns); excluded from initial ML feature set."
        )
    if col in low_var_set or nuniq <= 1:
        return (
            f"Constant or near-constant column (unique non-null={nuniq}, flagged in low-variance "
            "audit); excluded to avoid non-informative features."
        )
    if col in {"SLD012", "SLD013", "Sleep_Category", "SLQ300", "SLQ310", "SLQ320", "SLQ330"}:
        return (
            "Redundant or raw clock-string sleep variable; sleep duration is cleanly captured "
            "by Average_Sleep_Hours."
        )
    if col in {"PAD790Q", "PAD790U", "PAD800", "PAD810Q", "PAD810U", "PAD820"}:
        return (
            "Raw/intermediate PA questionnaire field with mixed units or skip-pattern missingness "
            f"({miss_pct:.2f}%); subsumed by Moderate/Vigorous_Activity_Weekly and "
            "Moderate/Vigorous_Activity_Minutes_Weekly."
        )
    if col == "Total_Activity_Minutes_Weekly":
        return (
            "Exact linear sum of Moderate_Activity_Minutes_Weekly and "
            "Vigorous_Activity_Minutes_Weekly (r=0.909 with moderate); excluded to avoid collinearity."
        )
    if col == "Sedentary_Category":
        return "Binned version of continuous sitting minutes (PAD680); excluded to avoid redundancy."
    if col == "Reported_Ever_Condition_Count":
        return (
            "Deterministic aggregate sum of MCQ160A-MCQ160P; excluded to avoid collinearity "
            "with the 9 selected specific chronic condition flags (and misses asthma MCQ010)."
        )
    if col == "DRQSDIET":
        return (
            "Generic Yes/No special-diet status (38.35% missing) without restriction type; "
            "cannot identify specific dietary restrictions (DRQSDT* flags are >94% missing)."
        )
    if col == "RIAGENDR":
        return "Demographic gender column; excluded because Gender is not among the 14 requested user inputs."
    if col in {"MCQ220", "AGQ030", "MCQ053", "MCQ550", "MCQ560", "OSQ230"}:
        return (
            "Medical/skeletal item outside the targeted candidate condition set (MCQ010, MCQ160A-P) "
            "or unrelated to lifestyle recommendation profiling (e.g., AGQ030 hay fever is not food allergy)."
        )
    if col in {"DBQ301", "DBQ330", "DBQ930", "DBQ935", "DBQ940", "DBQ945", "DBQ095Z", "DBD100",
               "DRQSPREP", "DR1STY", "DR2STY", "DR1_300", "DR2_300"}:
        return "Dietary behavior/salt/meal-shopping habit unrelated to the 14 requested user inputs."
    if col.startswith(("DRD340", "DRD350", "DRD360", "DRD370")):
        return "Specific fish/shellfish consumption variable unrelated to the 14 requested user inputs."
    if col.startswith(("DR1", "DR2")):
        return (
            "Detailed Day 1/Day 2 macro/micronutrient, fatty-acid subcomponent, or food count "
            "unrelated to the 14 requested user inputs (only total water & calories are requested)."
        )
    return f"Excluded as unrelated to the 14 requested user inputs ({desc})."


def run_feature_selection() -> None:
    """Execute Stage 17 feature selection audit and write all output deliverables."""
    print("=" * 72)
    print("STAGE 17: FINAL FEATURE SELECTION")
    print("=" * 72)

    train_hash_before = sha256(TRAIN_PATH)
    test_hash_before = sha256(TEST_PATH)

    # Read ONLY Corrected_Training_dataset.csv and metadata reports
    train_df = pd.read_csv(TRAIN_PATH)
    feature_rep = pd.read_csv(FEATURE_REPORT_PATH).set_index("Column_Name")
    high_missing_df = pd.read_csv(HIGH_MISSING_PATH)
    low_var_df = pd.read_csv(LOW_VAR_PATH)

    high_missing_set = set(high_missing_df["Column_Name"])
    low_var_set = set(low_var_df["Column_Name"])
    total_rows = len(train_df)

    print(f"Loaded Corrected_Training_dataset.csv: shape={train_df.shape}")
    print(f"High-missingness (>70%) excluded set: {len(high_missing_set)} columns")
    print(f"Low/zero-variance excluded set: {len(low_var_set)} columns")

    combined_series_map = compute_in_memory_combined_features(train_df)
    selected_source_cols = set()
    for spec in SELECTED_FEATURE_SPECS:
        for src in [s.strip() for s in spec["Source_Columns"].split(",")]:
            selected_source_cols.add(src)

    # Build Final_Selected_Features.csv
    selected_rows = []
    for spec in SELECTED_FEATURE_SPECS:
        col = spec["Column_Name"]
        series = (
            combined_series_map[col]
            if col in combined_series_map
            else train_df[col]
        )

        # Safety checks against exclusion rules
        assert col not in high_missing_set, f"{col} is in high-missing set!"
        assert col not in low_var_set, f"{col} is in low-variance set!"
        assert col not in ADMIN_WEIGHT_COLS and col != "SEQN" and col != "BMXBMI"

        miss_cnt = int(series.isna().sum())
        miss_pct = round((miss_cnt / total_rows) * 100.0, 2)
        nuniq = int(series.nunique(dropna=True))
        assert miss_pct < 70.0, f"{col} exceeds 70% missingness!"
        assert nuniq >= 2, f"{col} is constant!"

        dtype_str = spec["Data_Type_Override"] or str(series.dtype)
        selected_rows.append(
            {
                "Column_Name": col,
                "Source_Columns": spec["Source_Columns"],
                "Feature_Description": spec["Feature_Description"],
                "User_Input_Category": spec["User_Input_Category"],
                "Missing_Count": miss_cnt,
                "Missing_Percentage": miss_pct,
                "Data_Type": dtype_str,
                "Unique_Non_Null_Values": nuniq,
                "Selection_Reason": spec["Selection_Reason"],
            }
        )

    selected_df = pd.DataFrame(selected_rows)

    # Build Excluded_Features.csv across ALL non-selected columns in Corrected_Training_dataset.csv
    # plus the non-existent DR1TWS/DR2TWS candidate names verified absent.
    excluded_rows = []
    for col in train_df.columns:
        if col in selected_source_cols and col not in {"DR1_320Z", "DR2_320Z", "DR1TKCAL", "DR2TKCAL"}:
            continue
        series = train_df[col]
        miss_cnt = int(series.isna().sum())
        miss_pct = round((miss_cnt / total_rows) * 100.0, 2)
        nuniq = int(series.nunique(dropna=True))
        desc = (
            str(feature_rep.loc[col, "Description"])
            if col in feature_rep.index
            else "NHANES variable"
        )
        category = (
            str(feature_rep.loc[col, "Category"])
            if col in feature_rep.index
            else "Unclassified"
        )
        reason = classify_exclusion_reason(
            col=col,
            miss_pct=miss_pct,
            nuniq=nuniq,
            high_missing_set=high_missing_set,
            low_var_set=low_var_set,
            desc=desc,
        )
        excluded_rows.append(
            {
                "Column_Name": col,
                "Domain_Category": category,
                "Description": desc,
                "In_Corrected_Dataset": "Yes",
                "Missing_Percentage": miss_pct,
                "Data_Type": str(series.dtype),
                "Reason_for_Exclusion": reason,
            }
        )

    for absent_col in ("DR1TWS", "DR2TWS"):
        excluded_rows.append(
            {
                "Column_Name": absent_col,
                "Domain_Category": "C. Dietary intake features",
                "Description": "Candidate water intake name (not present in NHANES 2021-2023)",
                "In_Corrected_Dataset": "No",
                "Missing_Percentage": np.nan,
                "Data_Type": "N/A",
                "Reason_for_Exclusion": (
                    "Column does not exist in DR1TOT_L/DR2TOT_L or Corrected_Training_dataset.csv; "
                    "plain water intake is instead recorded in DR1_320Z and DR2_320Z (combined into "
                    "Average_Water_Intake_gm), while DR1TWSZ/DR2TWSZ code tap water source."
                ),
            }
        )

    excluded_df = pd.DataFrame(excluded_rows)
    unavailable_df = pd.DataFrame(UNAVAILABLE_INPUT_SPECS)

    # Build Domain_Wise_Feature_Summary.csv
    domain_order = [
        "A. Demographic features",
        "B. BMI and body measurement features",
        "C. Dietary intake features",
        "D. Physical activity features",
        "E. Sleep features",
        "F. Medical condition features",
        "G. Dietary behaviour features",
    ]
    domain_selected_map = {
        "A. Demographic features": ["RIDAGEYR"],
        "B. BMI and body measurement features": ["BMXWT", "BMXHT"],
        "C. Dietary intake features": ["Average_Water_Intake_gm", "Average_Calorie_Intake_kcal"],
        "D. Physical activity features": [
            "PAD680",
            "Moderate_Activity_Weekly",
            "Vigorous_Activity_Weekly",
            "Moderate_Activity_Minutes_Weekly",
            "Vigorous_Activity_Minutes_Weekly",
        ],
        "E. Sleep features": ["Average_Sleep_Hours"],
        "F. Medical condition features": [
            "MCQ010", "MCQ160A", "MCQ160B", "MCQ160C", "MCQ160D",
            "MCQ160E", "MCQ160F", "MCQ160L", "MCQ160M", "MCQ160P",
        ],
        "G. Dietary behaviour features": [],
    }

    domain_rows = []
    for dom in domain_order:
        dom_cols = feature_rep.index[feature_rep["Category"] == dom].tolist()
        sel_cols = domain_selected_map[dom]
        sel_sub = selected_df[selected_df["Column_Name"].isin(sel_cols)]
        hm_cnt = sum(1 for c in dom_cols if c in high_missing_set)
        lv_cnt = sum(1 for c in dom_cols if c in low_var_set)
        raw_selected_cnt = len(
            [c for c in sel_cols if c in train_df.columns]
        )
        combined_cnt = len(sel_cols) - raw_selected_cnt
        source_replaced_cnt = 4 if dom == "C. Dietary intake features" else 0
        excluded_cnt = len(dom_cols) - raw_selected_cnt

        mean_miss = round(float(sel_sub["Missing_Percentage"].mean()), 2) if len(sel_sub) else np.nan
        max_miss = round(float(sel_sub["Missing_Percentage"].max()), 2) if len(sel_sub) else np.nan
        mapped_inputs = ", ".join(dict.fromkeys(sel_sub["User_Input_Category"].tolist())) or "None"

        note = (
            "2 combined 2-day averages created from 4 raw Day 1/Day 2 columns (DR1_320Z, DR2_320Z, DR1TKCAL, DR2TKCAL)."
            if source_replaced_cnt
            else (
                "All columns excluded (meal delivery/shopping behaviors unrelated to the 14 requested inputs)."
                if len(sel_cols) == 0
                else "Direct/engineered reliable features retained."
            )
        )

        domain_rows.append(
            {
                "NHANES_Domain": dom,
                "Original_Columns_In_Dataset": len(dom_cols),
                "Selected_Existing_Columns": raw_selected_cnt,
                "Selected_Combined_Features": combined_cnt,
                "Total_Final_Selected_Features": len(sel_cols),
                "Excluded_Dataset_Columns": excluded_cnt,
                "High_Missing_gt70_Columns": hm_cnt,
                "Constant_Or_Near_Constant_Columns": lv_cnt,
                "Selected_Mean_Missing_Pct": mean_miss,
                "Selected_Max_Missing_Pct": max_miss,
                "Mapped_User_Inputs": mapped_inputs,
                "Domain_Notes": note,
            }
        )

    domain_summary_df = pd.DataFrame(domain_rows)

    # Save CSV outputs
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    selected_path = OUT_DIR / "Final_Selected_Features.csv"
    excluded_path = OUT_DIR / "Excluded_Features.csv"
    unavailable_path = OUT_DIR / "Unavailable_User_Inputs.csv"
    domain_path = OUT_DIR / "Domain_Wise_Feature_Summary.csv"
    report_path = OUT_DIR / "Final_Feature_Selection_Report.txt"

    selected_df.to_csv(selected_path, index=False)
    excluded_df.to_csv(excluded_path, index=False)
    unavailable_df.to_csv(unavailable_path, index=False)
    domain_summary_df.to_csv(domain_path, index=False)

    # Build Final_Feature_Selection_Report.txt
    supported_inputs = [
        ("1. Weight", "Supported", "BMXWT"),
        ("2. Height", "Supported", "BMXHT"),
        ("3. Age", "Supported", "RIDAGEYR"),
        ("4. Steps", "Unavailable", "None (not collected in NHANES L-cycle)"),
        ("5. Water intake", "Supported (via DR1_320Z/DR2_320Z)", "Average_Water_Intake_gm"),
        ("6. Calorie intake", "Supported", "Average_Calorie_Intake_kcal"),
        ("7. Sleep", "Supported", "Average_Sleep_Hours"),
        ("8. Activity level", "Partially Supported (LTPA + sitting)", "PAD680, Moderate_Activity_Minutes_Weekly, Vigorous_Activity_Minutes_Weekly"),
        ("9. Exercise frequency", "Supported", "Moderate_Activity_Weekly, Vigorous_Activity_Weekly"),
        ("10. Exercise duration", "Supported", "Moderate_Activity_Minutes_Weekly, Vigorous_Activity_Minutes_Weekly"),
        ("11. Exercise type", "Unavailable", "None (only moderate vs vigorous intensity recorded)"),
        ("12. Existing health conditions", "Supported (10 chronic indicators)", "MCQ010, MCQ160A-P (10 flags)"),
        ("13. Dietary restrictions", "Unavailable / Unreliable", "None (DRQSDT* >94% missing & constant; DRQSDIET lacks restriction type)"),
        ("14. Food allergies", "Unavailable", "None (not collected in NHANES; AGQ030 is hay fever)"),
    ]

    lines = [
        "=" * 82,
        "STAGE 17: FINAL FEATURE SELECTION REPORT",
        "BMI AND HEALTH PROFILER - ML RECOMMENDATION MODULE",
        "=" * 82,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Training Dataset Analyzed: {TRAIN_PATH} (shape={train_df.shape})",
        "Testing Dataset Accessed : NONE (0 rows read; 80:20 split strictly preserved)",
        "",
        "-" * 82,
        "1. SELECTION METHODOLOGY",
        "-" * 82,
        "  1) Analyzed strictly Corrected_Training_dataset.csv (n=6,247 adults, 309 columns).",
        "  2) Verified every candidate column against raw NHANES metadata and Stage 16",
        "     corrected data-quality reports (Feature_selection_report_corrected.csv,",
        "     High_Missing_Column_Decisions.csv, Low_Variance_Column_Decisions.csv).",
        "  3) Mapped verified, reliable columns to the 14 requested user inputs only.",
        "  4) Eliminated Day 1 / Day 2 dietary recall duplication by specifying two",
        "     documented 2-day mean features (Average_Water_Intake_gm from DR1_320Z &",
        "     DR2_320Z; Average_Calorie_Intake_kcal from DR1TKCAL & DR2TKCAL) using",
        "     available reliable recalls (evaluated in memory without modifying datasets).",
        "  5) Excluded SEQN, survey weights/admin columns, BMI (BMXBMI), quality flags,",
        "     all 56 high-missingness (>70%) columns, all 23 constant/near-constant columns,",
        "     redundant intermediate/binned columns, and unrelated dietary/medical fields.",
        "  6) Performed NO imputation, scaling, encoding, model training, or dataset edits.",
        "",
        "-" * 82,
        f"2. FINAL SELECTED FEATURES ({len(selected_df)} FEATURES)",
        "-" * 82,
        f"{'Feature':<34} {'User Input':<30} {'Miss %':>7} {'Dtype':<8}",
    ]
    for _, row in selected_df.iterrows():
        lines.append(
            f"{row['Column_Name']:<34} {row['User_Input_Category']:<30} "
            f"{row['Missing_Percentage']:>6.2f}% {row['Data_Type']:<8}"
        )

    lines.extend([
        "",
        "-" * 82,
        "3. MAPPING OF THE 14 REQUESTED USER INPUTS",
        "-" * 82,
    ])
    for inp, status, cols in supported_inputs:
        lines.append(f"  {inp:<32} | {status:<34} | {cols}")

    lines.extend([
        "",
        "-" * 82,
        "4. MISSINGNESS ANALYSIS ON CORRECTED_TRAINING_DATASET.CSV",
        "-" * 82,
        f"  - Demographics (RIDAGEYR): 0.00% missing (6,247/6,247 valid).",
        f"  - Chronic conditions (MCQ010, MCQ160A-P): 0.10% to 0.48% missing.",
        f"  - Physical activity (Moderate/Vigorous weekly freq & min, PAD680): 0.61% to 1.02% missing",
        f"    (genuine zeros were restored from PAQ_L.xpt in Stage 16).",
        f"  - Sleep (Average_Sleep_Hours): 1.71% missing (6,140/6,247 valid).",
        f"  - Anthropometry (BMXWT, BMXHT): 23.18% and 23.04% missing (exam non-response).",
        f"  - Dietary averages (Average_Water_Intake_gm, Average_Calorie_Intake_kcal): 38.31% missing",
        f"    (reflects 2,393 adults without a reliable dietary recall; DR2 available for 3,440/3,854).",
        "  - Note on Feature_selection_report_corrected.csv: Stage 16 left original pre-rebuild PA",
        "    missingness figures inside that metadata CSV; all Stage 17 percentages were freshly",
        "    computed directly on Corrected_Training_dataset.csv.",
        "",
        "-" * 82,
        "5. EXCLUDED FEATURES SUMMARY",
        "-" * 82,
        f"  - Dataset columns excluded: {len(excluded_df[excluded_df['In_Corrected_Dataset'] == 'Yes'])} / {train_df.shape[1]}",
        f"    (19 selected directly + 4 raw Day 1/Day 2 columns combined into 2 averages = 23 source cols).",
        f"  - High-missingness (>70%) columns excluded: {len(high_missing_set)} (incl. DRQSDT1-12, DRQSDT91, MCQ follow-ups).",
        f"  - Constant / near-constant columns excluded: {len(low_var_set)}.",
        "  - Survey weights/admin & ID excluded: SEQN, WTDRD1, WTDR2D, DR*DRSTZ, DR*EXMER, DRABF, DRDINT, DR*DBIH/DAY/LANG/MRESP/HELP.",
        "  - Target-derived / redundant exclusions: BMXBMI, SLD012, SLD013, Sleep_Category, SLQ300-330,",
        "    PAD790Q/U, PAD800, PAD810Q/U, PAD820, Total_Activity_Minutes_Weekly, Sedentary_Category,",
        "    Reported_Ever_Condition_Count, DR1_320Z/DR2_320Z/DR1TKCAL/DR2TKCAL (replaced by 2-day means).",
        "  - Candidate name discrepancy verified: DR1TWS and DR2TWS are NOT in NHANES 2021-2023;",
        "    DR1_320Z and DR2_320Z are the actual plain water intake (gm) columns.",
        "",
        "-" * 82,
        "6. LIMITATIONS OF NHANES DATA FOR THIS RECOMMENDATION SYSTEM",
        "-" * 82,
        "  1) Missing user-input domains: Daily steps, specific exercise type, specific dietary",
        "     restrictions, and food allergies are unavailable or unreliable in NHANES L-cycle.",
        "     These must be handled at the application/rule layer (e.g., Java backend + frontend)",
        "     rather than inferred from proxy NHANES columns.",
        "  2) Dietary recall missingness & self-report bias: ~38.31% of adults lack a reliable",
        "     24-hour dietary recall, and self-reported calories/water are subject to under-reporting.",
        "  3) Self-reported medical history: MCQ010/MCQ160A-P capture 'ever diagnosed' rather than",
        "     current disease severity or active treatment; diabetes/hypertension are not in MCQ_L.",
        "  4) Sleep boundary censoring & age top-coding: SLD012/SLD013 censor <3h as 2 and >=14h as 14;",
        "     RIDAGEYR top-codes ages >=80 as 80.",
        "  5) Cross-sectional design: NHANES captures single-time-point associations, not longitudinal",
        "     intervention outcomes.",
        "",
        "-" * 82,
        "7. PRESERVATION & INTEGRITY CHECKS",
        "-" * 82,
    ])

    train_hash_after = sha256(TRAIN_PATH)
    test_hash_after = sha256(TEST_PATH)
    assert train_hash_before == train_hash_after, "Training dataset hash changed!"
    assert test_hash_before == test_hash_after, "Testing dataset hash changed!"

    lines.extend([
        f"  [PASS] Corrected_Training_dataset.csv SHA-256 unchanged: {train_hash_after}",
        f"  [PASS] Corrected_Testing_dataset.csv  SHA-256 unchanged: {test_hash_after}",
        "  [PASS] Zero imputation, scaling, encoding, or model training performed.",
        "=" * 82,
    ])

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"\nSaved all outputs to: {OUT_DIR}")
    print(f"  1. {selected_path.name} ({len(selected_df)} features)")
    print(f"  2. {excluded_path.name} ({len(excluded_df)} rows)")
    print(f"  3. {unavailable_path.name} ({len(unavailable_df)} inputs)")
    print(f"  4. {domain_path.name} ({len(domain_summary_df)} domains)")
    print(f"  5. {report_path.name}")
    print("STAGE 17 EXECUTION COMPLETED")


if __name__ == "__main__":
    run_feature_selection()
