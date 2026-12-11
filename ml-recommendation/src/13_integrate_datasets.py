"""
Stage 13: NHANES Dataset Integration, Feature Selection Analysis, and Train-Test Splitting
===========================================================================================

Integrates the seven cleaned NHANES adult datasets using SEQN as the participant
identifier (LEFT JOINs onto DEMO_BMX_adults.csv), preserves all missing values,
validates merge integrity, generates a comprehensive feature selection analysis
report without deleting any features, and performs an 80:20 participant-level
train-test split.

Run from the `ml-recommendation` directory:
    python src/13_integrate_datasets.py
"""

from pathlib import Path
import sys
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

try:
    import pyreadstat
except ImportError:
    pyreadstat = None


# ==============================================================================
# 1. PROJECT PATHS & CONFIGURATION
# ==============================================================================

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

BASE_DATASET_NAME = "DEMO_BMX_adults.csv"

INPUT_DATASETS = [
    "DEMO_BMX_adults.csv",
    "DR1TOT_L_reliable.csv",
    "DR2TOT_L_reliable.csv",
    "Medical_cleaned.csv",
    "Physical_activity_cleaned.csv",
    "Sleep_cleaned.csv",
    "Dietary_behaviour_cleaned.csv",
]

OUTPUT_FILES = {
    "integrated": PROCESSED_DIR / "Integrated_NHANES_dataset.csv",
    "train": PROCESSED_DIR / "Training_dataset.csv",
    "test": PROCESSED_DIR / "Testing_dataset.csv",
    "feature_report": PROCESSED_DIR / "Feature_selection_report.csv",
    "integration_report": PROCESSED_DIR / "Integration_report.txt",
}

SHARED_DIETARY_METADATA_COLS = ["WTDRD1", "WTDR2D", "DRABF", "DRDINT"]

# Thresholds used in feature-selection diagnostics (no features are dropped)
EXCESSIVE_MISSING_THRESHOLD_PCT = 70.0
RANDOM_STATE = 42
TEST_SIZE = 0.20


# ==============================================================================
# 2. SAFETY CHECKS & DATA LOADING HELPERS
# ==============================================================================

def verify_input_and_output_paths() -> None:
    """Verify all required input files exist and no target output file exists."""
    if not PROCESSED_DIR.exists():
        raise FileNotFoundError(
            f"Processed data directory not found: {PROCESSED_DIR}"
        )

    missing_inputs = [
        name for name in INPUT_DATASETS if not (PROCESSED_DIR / name).is_file()
    ]
    if missing_inputs:
        raise FileNotFoundError(
            f"Missing required processed dataset(s): {missing_inputs}"
        )

    existing_outputs = [
        str(path) for path in OUTPUT_FILES.values() if path.exists()
    ]
    if existing_outputs:
        raise FileExistsError(
            "Refusing to overwrite existing output file(s). "
            "Remove or rename them first if regeneration is intended:\n"
            + "\n".join(f"  - {p}" for p in existing_outputs)
        )


def inspect_dataset_before_merge(df: pd.DataFrame, dataset_name: str) -> dict:
    """
    Validate SEQN integrity and collect pre-merge statistics for a dataset.
    Raises ValueError if SEQN is missing or duplicate SEQNs are detected.
    """
    has_seqn = "SEQN" in df.columns
    if not has_seqn:
        raise ValueError(f"[{dataset_name}] Required identifier column 'SEQN' not found.")

    missing_seqn = int(df["SEQN"].isna().sum())
    dup_mask = df["SEQN"].duplicated(keep=False)
    dup_seqn_count = int(df["SEQN"].duplicated().sum())
    unique_seqn = int(df["SEQN"].nunique(dropna=True))

    stats = {
        "dataset": dataset_name,
        "rows": int(df.shape[0]),
        "cols": int(df.shape[1]),
        "has_seqn": has_seqn,
        "missing_seqn": missing_seqn,
        "duplicate_seqn": dup_seqn_count,
        "unique_seqn": unique_seqn,
    }

    print(
        f"  - {dataset_name}: shape={df.shape}, SEQN_exists={has_seqn}, "
        f"missing_SEQN={missing_seqn}, duplicate_SEQN={dup_seqn_count}, "
        f"unique_SEQN={unique_seqn}"
    )

    if missing_seqn > 0:
        raise ValueError(
            f"[{dataset_name}] Found {missing_seqn} missing SEQN value(s). "
            "Investigate before merging."
        )

    if dup_seqn_count > 0:
        dup_ids = df.loc[dup_mask, "SEQN"].unique()[:10].tolist()
        raise ValueError(
            f"[{dataset_name}] Found {dup_seqn_count} duplicate SEQN record(s) "
            f"(sample IDs: {dup_ids}). Do not arbitrarily delete; investigate first."
        )

    return stats


def load_all_datasets() -> tuple[dict[str, pd.DataFrame], list[dict]]:
    """Load all 7 cleaned datasets and run pre-merge SEQN diagnostics."""
    print("\n[Step 1] Loading cleaned datasets and checking SEQN integrity...")
    datasets: dict[str, pd.DataFrame] = {}
    pre_merge_stats: list[dict] = []

    for filename in INPUT_DATASETS:
        file_path = PROCESSED_DIR / filename
        df = pd.read_csv(file_path)
        stats = inspect_dataset_before_merge(df, filename)
        datasets[filename] = df
        pre_merge_stats.append(stats)

    return datasets, pre_merge_stats


# ==============================================================================
# 3. DATASET INTEGRATION (LEFT JOINS ON SEQN)
# ==============================================================================

def check_dietary_overlap(
    dr1: pd.DataFrame,
    dr2: pd.DataFrame,
    base_ids: set,
) -> dict:
    """
    Inspect the 4 shared survey/administration columns between Day 1 and Day 2
    dietary datasets so horizontal merging preserves all Day 1 & Day 2 nutrients
    cleanly without creating duplicate `_x` / `_y` columns.
    """
    overlapping_ids = set(dr1["SEQN"]) & set(dr2["SEQN"])
    dr2_only_ids = set(dr2["SEQN"]) - set(dr1["SEQN"])
    dr2_only_in_base = dr2_only_ids & base_ids

    both = pd.merge(
        dr1[["SEQN"] + SHARED_DIETARY_METADATA_COLS],
        dr2[["SEQN"] + SHARED_DIETARY_METADATA_COLS],
        on="SEQN",
        suffixes=("_dr1", "_dr2"),
    )

    all_identical = True
    col_equality = {}
    for col in SHARED_DIETARY_METADATA_COLS:
        c1, c2 = f"{col}_dr1", f"{col}_dr2"
        eq_mask = (both[c1] == both[c2]) | (both[c1].isna() & both[c2].isna())
        eq_count = int(eq_mask.sum())
        col_equality[col] = (eq_count, len(both))
        if eq_count != len(both):
            all_identical = False

    return {
        "dr1_dr2_overlap_count": len(overlapping_ids),
        "dr2_only_total": len(dr2_only_ids),
        "dr2_only_in_adult_base": len(dr2_only_in_base),
        "shared_cols_identical": all_identical,
        "shared_col_equality": col_equality,
    }


def integrate_datasets(
    datasets: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, list[dict], dict, dict[str, str]]:
    """
    Perform sequential LEFT JOINs onto DEMO_BMX_adults.csv using SEQN.
    Tracks column provenance (`col_to_source`) and merge diagnostics.
    """
    print("\n[Step 2] Integrating datasets via LEFT JOIN on SEQN...")

    base_df = datasets[BASE_DATASET_NAME].copy()
    base_ids = set(base_df["SEQN"])

    # Track which dataset each column originates from
    col_to_source: dict[str, str] = {col: BASE_DATASET_NAME for col in base_df.columns}

    merge_logs: list[dict] = [
        {
            "step": "Base: DEMO_BMX_adults.csv",
            "matched_base_participants": len(base_ids),
            "rows_after_merge": int(base_df.shape[0]),
            "cols_after_merge": int(base_df.shape[1]),
        }
    ]
    print(f"  - Base ({BASE_DATASET_NAME}): shape={base_df.shape}")

    integrated = base_df

    # --- Horizontal Dietary Integration: Day 1 + Day 2 ---
    dr1 = datasets["DR1TOT_L_reliable.csv"]
    dr2 = datasets["DR2TOT_L_reliable.csv"]

    dietary_overlap_info = check_dietary_overlap(dr1, dr2, base_ids)
    print(
        "  - Dietary overlap check: "
        f"{dietary_overlap_info['dr1_dr2_overlap_count']} in both DR1 & DR2, "
        f"{dietary_overlap_info['dr2_only_in_adult_base']} DR2-only adults in base, "
        f"shared metadata identical={dietary_overlap_info['shared_cols_identical']}"
    )

    # Merge Day 1 dietary intake
    dr1_matched = int(integrated["SEQN"].isin(dr1["SEQN"]).sum())
    integrated = pd.merge(
        integrated,
        dr1,
        on="SEQN",
        how="left",
        validate="one_to_one",
    )
    for col in dr1.columns:
        if col != "SEQN":
            col_to_source[col] = "DR1TOT_L_reliable.csv"

    merge_logs.append(
        {
            "step": "+ DR1TOT_L_reliable.csv (Day 1)",
            "matched_base_participants": dr1_matched,
            "rows_after_merge": int(integrated.shape[0]),
            "cols_after_merge": int(integrated.shape[1]),
        }
    )
    print(
        f"  - After + DR1TOT_L_reliable.csv: shape={integrated.shape}, "
        f"matched={dr1_matched}/{len(base_ids)}"
    )

    # Merge Day 2 dietary intake horizontally.
    # Avoid duplicating WTDRD1, WTDR2D, DRABF, DRDINT when identical/subset;
    # if any DR2-only adult ever existed, coalesce missing metadata cleanly.
    dr2_matched = int(integrated["SEQN"].isin(dr2["SEQN"]).sum())
    if (
        dietary_overlap_info["shared_cols_identical"]
        and dietary_overlap_info["dr2_only_in_adult_base"] == 0
    ):
        dr2_to_merge = dr2.drop(columns=SHARED_DIETARY_METADATA_COLS)
    else:
        dr2_to_merge = dr2.rename(
            columns={c: f"{c}_DR2" for c in SHARED_DIETARY_METADATA_COLS}
        )

    integrated = pd.merge(
        integrated,
        dr2_to_merge,
        on="SEQN",
        how="left",
        validate="one_to_one",
    )
    for col in dr2_to_merge.columns:
        if col != "SEQN":
            col_to_source[col] = "DR2TOT_L_reliable.csv"

    merge_logs.append(
        {
            "step": "+ DR2TOT_L_reliable.csv (Day 2)",
            "matched_base_participants": dr2_matched,
            "rows_after_merge": int(integrated.shape[0]),
            "cols_after_merge": int(integrated.shape[1]),
        }
    )
    print(
        f"  - After + DR2TOT_L_reliable.csv: shape={integrated.shape}, "
        f"matched={dr2_matched}/{len(base_ids)}"
    )

    # --- Merge Remaining Four Domain Datasets ---
    remaining_datasets = [
        "Medical_cleaned.csv",
        "Physical_activity_cleaned.csv",
        "Sleep_cleaned.csv",
        "Dietary_behaviour_cleaned.csv",
    ]

    for filename in remaining_datasets:
        right_df = datasets[filename]
        overlapping_non_key = (set(integrated.columns) & set(right_df.columns)) - {"SEQN"}
        if overlapping_non_key:
            raise ValueError(
                f"Unexpected overlapping column(s) with {filename}: {sorted(overlapping_non_key)}"
            )

        matched_count = int(integrated["SEQN"].isin(right_df["SEQN"]).sum())
        integrated = pd.merge(
            integrated,
            right_df,
            on="SEQN",
            how="left",
            validate="one_to_one",
        )
        for col in right_df.columns:
            if col != "SEQN":
                col_to_source[col] = filename

        merge_logs.append(
            {
                "step": f"+ {filename}",
                "matched_base_participants": matched_count,
                "rows_after_merge": int(integrated.shape[0]),
                "cols_after_merge": int(integrated.shape[1]),
            }
        )
        print(
            f"  - After + {filename}: shape={integrated.shape}, "
            f"matched={matched_count}/{len(base_ids)}"
        )

    return integrated, merge_logs, dietary_overlap_info, col_to_source


# ==============================================================================
# 4. INTEGRATION VALIDATION & REPORT GENERATION
# ==============================================================================

def validate_integration(
    integrated: pd.DataFrame,
    base_df: pd.DataFrame,
) -> dict:
    """Verify no duplicates, no missing SEQNs, and exact base participant retention."""
    print("\n[Step 3] Validating integrated dataset...")

    base_seqns = set(base_df["SEQN"])
    final_seqns = set(integrated["SEQN"].dropna())

    checks = {
        "final_rows": int(integrated.shape[0]),
        "final_cols": int(integrated.shape[1]),
        "unique_seqn": int(integrated["SEQN"].nunique(dropna=True)),
        "duplicate_seqn": int(integrated["SEQN"].duplicated().sum()),
        "missing_seqn": int(integrated["SEQN"].isna().sum()),
        "base_participants_retained": len(base_seqns & final_seqns),
        "exact_row_count_preserved": len(integrated) == len(base_df),
        "exact_seqn_set_preserved": base_seqns == final_seqns,
        "no_duplicate_participants": int(integrated["SEQN"].duplicated().sum()) == 0,
        "no_missing_seqn": int(integrated["SEQN"].isna().sum()) == 0,
    }

    all_passed = (
        checks["exact_row_count_preserved"]
        and checks["exact_seqn_set_preserved"]
        and checks["no_duplicate_participants"]
        and checks["no_missing_seqn"]
    )
    checks["all_validations_passed"] = all_passed

    print(
        f"  - Final shape: ({checks['final_rows']}, {checks['final_cols']}), "
        f"unique SEQN={checks['unique_seqn']}, duplicates={checks['duplicate_seqn']}, "
        f"missing SEQN={checks['missing_seqn']}"
    )
    print(f"  - All validation checks passed: {all_passed}")

    if not all_passed:
        raise AssertionError(f"Integration validation failed: {checks}")

    return checks


def write_integration_report(
    report_path: Path,
    pre_merge_stats: list[dict],
    merge_logs: list[dict],
    dietary_overlap_info: dict,
    validation_checks: dict,
    integrated: pd.DataFrame,
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    split_checks: dict,
) -> None:
    """Write detailed Integration_report.txt summarizing all checks and missingness."""
    lines: list[str] = []
    lines.append("=" * 80)
    lines.append("NHANES DATASET INTEGRATION & VALIDATION REPORT")
    lines.append("=" * 80)
    lines.append(f"Base Dataset: {BASE_DATASET_NAME} (adults aged >= 20)")
    lines.append("Join Strategy: Sequential LEFT JOIN on SEQN (one-to-one validated)")
    lines.append("Missing Value Policy: Preserved as NaN (no zero-filling, no row/col drops)")
    lines.append("")

    lines.append("-" * 80)
    lines.append("1. ORIGINAL DATASET SHAPES & SEQN CHECKS")
    lines.append("-" * 80)
    lines.append(
        f"{'Dataset':<34} {'Rows':>7} {'Cols':>6} {'Unique SEQN':>12} "
        f"{'Missing SEQN':>13} {'Dup SEQN':>9}"
    )
    for st in pre_merge_stats:
        lines.append(
            f"{st['dataset']:<34} {st['rows']:>7} {st['cols']:>6} "
            f"{st['unique_seqn']:>12} {st['missing_seqn']:>13} {st['duplicate_seqn']:>9}"
        )
    lines.append("")

    lines.append("-" * 80)
    lines.append("2. HORIZONTAL DIETARY INTEGRATION (DR1 + DR2) CHECK")
    lines.append("-" * 80)
    lines.append(
        f"Participants in both DR1TOT_L_reliable and DR2TOT_L_reliable: "
        f"{dietary_overlap_info['dr1_dr2_overlap_count']}"
    )
    lines.append(
        f"DR2-only participants present in adult base: "
        f"{dietary_overlap_info['dr2_only_in_adult_base']}"
    )
    lines.append(
        "Shared metadata columns (WTDRD1, WTDR2D, DRABF, DRDINT) identical across DR1 & DR2: "
        f"{dietary_overlap_info['shared_cols_identical']}"
    )
    for col, (eq_cnt, total_cnt) in dietary_overlap_info["shared_col_equality"].items():
        lines.append(f"  - {col}: {eq_cnt}/{total_cnt} identical")
    lines.append(
        "Handling: Kept one clean copy of the 4 shared dietary metadata columns from Day 1 "
        "and merged all Day 2 nutrient/recall columns horizontally without _x/_y suffixes."
    )
    lines.append("")

    lines.append("-" * 80)
    lines.append("3. SEQUENTIAL MERGE PROGRESS")
    lines.append("-" * 80)
    lines.append(
        f"{'Merge Step':<40} {'Matched Base IDs':>17} {'Rows':>8} {'Cols':>7}"
    )
    for log in merge_logs:
        lines.append(
            f"{log['step']:<40} {log['matched_base_participants']:>17} "
            f"{log['rows_after_merge']:>8} {log['cols_after_merge']:>7}"
        )
    lines.append("")

    lines.append("-" * 80)
    lines.append("4. FINAL INTEGRATION VALIDATION")
    lines.append("-" * 80)
    lines.append(
        f"Final Integrated Shape: ({validation_checks['final_rows']}, "
        f"{validation_checks['final_cols']})"
    )
    lines.append(f"Unique SEQN Values: {validation_checks['unique_seqn']}")
    lines.append(f"Duplicate SEQN Values: {validation_checks['duplicate_seqn']}")
    lines.append(f"Missing SEQN Values: {validation_checks['missing_seqn']}")
    lines.append(
        f"Base Participants Retained: {validation_checks['base_participants_retained']} "
        f"/ {validation_checks['final_rows']}"
    )
    lines.append(f"Exact Row Count Preserved: {validation_checks['exact_row_count_preserved']}")
    lines.append(f"Exact SEQN Set Preserved: {validation_checks['exact_seqn_set_preserved']}")
    lines.append(f"All Validations Passed: {validation_checks['all_validations_passed']}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("5. PARTICIPANT-LEVEL 80:20 TRAIN-TEST SPLIT VERIFICATION")
    lines.append("-" * 80)
    lines.append(f"random_state: {RANDOM_STATE}, test_size: {TEST_SIZE}")
    lines.append(f"Training Dataset Shape: {train_df.shape} ({split_checks['train_pct']:.2f}%)")
    lines.append(f"Testing Dataset Shape:  {test_df.shape} ({split_checks['test_pct']:.2f}%)")
    lines.append(f"Overlapping SEQNs between Train & Test: {split_checks['seqn_overlap']}")
    lines.append(f"Train Duplicate SEQNs: {split_checks['train_dup_seqn']}")
    lines.append(f"Test Duplicate SEQNs:  {split_checks['test_dup_seqn']}")
    lines.append(f"Union equals Full Integrated SEQNs: {split_checks['union_matches_base']}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("6. COLUMN-WISE MISSING VALUE REPORT (ALL INTEGRATED COLUMNS)")
    lines.append("-" * 80)
    lines.append(f"{'Column':<42} {'Missing Count':>14} {'Missing %':>11}")
    total_rows = len(integrated)
    for col in integrated.columns:
        miss_cnt = int(integrated[col].isna().sum())
        miss_pct = (miss_cnt / total_rows) * 100.0
        lines.append(f"{col:<42} {miss_cnt:>14} {miss_pct:>10.2f}%")

    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  - Saved integration report: {report_path}")


# ==============================================================================
# 5. FEATURE SELECTION ANALYSIS
# ==============================================================================

ENGINEERED_DESCRIPTIONS = {
    "Moderate_Activity_Weekly": (
        "Calculated frequency of moderate leisure-time physical activity per week (times/week)"
    ),
    "Vigorous_Activity_Weekly": (
        "Calculated frequency of vigorous leisure-time physical activity per week (times/week)"
    ),
    "Moderate_Activity_Minutes_Weekly": (
        "Calculated total moderate leisure-time physical activity duration per week (minutes/week)"
    ),
    "Vigorous_Activity_Minutes_Weekly": (
        "Calculated total vigorous leisure-time physical activity duration per week (minutes/week)"
    ),
    "Total_Activity_Minutes_Weekly": (
        "Sum of weekly moderate and vigorous leisure-time physical activity minutes (minutes/week)"
    ),
    "Sedentary_Category": (
        "Derived daily sitting time category based on PAD680 (<240 Low, 240-480 Moderate, >480 High)"
    ),
    "Average_Sleep_Hours": (
        "Weighted average daily sleep duration ((5*SLD012 + 2*SLD013) / 7 hours)"
    ),
    "Sleep_Estimate_Contains_Censored_Value": (
        "Boolean flag indicating whether SLD012 or SLD013 is boundary-coded (2=<3h or 14=>=14h)"
    ),
    "Sleep_Category": (
        "Derived sleep duration category (<7h Short Sleep, 7-9h 7-9 Hours, >9h Long Sleep)"
    ),
    "Reported_Ever_Condition_Count": (
        "Count of chronic medical conditions ever diagnosed (sum of Yes=1 across MCQ160A-P)"
    ),
    "Available_Condition_Responses": (
        "Number of valid Yes/No responses across the 9 MCQ160* medical condition questions"
    ),
}

# Dietary survey/interview metadata columns (not direct lifestyle/nutrition inputs)
DIETARY_ADMIN_WEIGHT_COLS = {
    "WTDRD1", "WTDR2D", "DR1DRSTZ", "DR2DRSTZ", "DR1EXMER", "DR2EXMER",
    "DRABF", "DRDINT", "DR1DBIH", "DR2DBIH", "DR1DAY", "DR2DAY",
    "DR1LANG", "DR2LANG", "DR1MRESP", "DR2MRESP", "DR1HELP", "DR2HELP",
}

# Categorical coded columns within NHANES numeric floats
CATEGORICAL_CODED_COLS = {
    "RIAGENDR", "DR1DAY", "DR2DAY", "DR1LANG", "DR2LANG", "DR1MRESP", "DR2MRESP",
    "DR1HELP", "DR2HELP", "DBQ095Z", "DBD100", "DRQSPREP", "DR1STY", "DR2STY",
    "DR1SKY", "DR2SKY", "DRQSDIET", "DR1_300", "DR2_300", "DR1TWSZ", "DR2TWSZ",
    "DRD340", "DRD360", "MCQ195", "MCQ230A", "MCQ230B", "MCQ230C", "MCQ230D",
    "PAD790U", "PAD810U", "Sedentary_Category", "Sleep_Category",
}

BINARY_CODED_PREFIXES = ("MCQ", "AGQ", "OSQ", "DBQ3", "DBQ9", "DRQSDT", "DRD350", "DRD370")


def load_raw_xpt_descriptions() -> dict[str, str]:
    """Read official NHANES variable descriptions from raw .xpt metadata."""
    descriptions: dict[str, str] = {}
    if pyreadstat is None or not RAW_DIR.exists():
        return descriptions

    for xpt_file in sorted(RAW_DIR.glob("*.xpt")):
        try:
            _, meta = pyreadstat.read_xport(
                xpt_file, metadataonly=True, encoding="latin1"
            )
            for col, label in meta.column_names_to_labels.items():
                if col not in descriptions and label:
                    descriptions[col] = str(label).strip()
        except Exception as exc:
            print(f"  [Warning] Could not read metadata from {xpt_file.name}: {exc}")

    return descriptions


def classify_feature_category(col: str, source_dataset: str) -> str:
    """Map every column to one of the 7 requested domain categories A..G."""
    if col in {"SEQN", "RIDAGEYR", "RIAGENDR"}:
        return "A. Demographic features"
    if col in {"BMXWT", "BMXHT", "BMXBMI"}:
        return "B. BMI and body measurement features"
    if source_dataset in {"DR1TOT_L_reliable.csv", "DR2TOT_L_reliable.csv"}:
        return "C. Dietary intake features"
    if source_dataset == "Physical_activity_cleaned.csv":
        return "D. Physical activity features"
    if source_dataset == "Sleep_cleaned.csv":
        return "E. Sleep features"
    if source_dataset == "Medical_cleaned.csv":
        return "F. Medical condition features"
    if source_dataset == "Dietary_behaviour_cleaned.csv":
        return "G. Dietary behaviour features"
    return "Unclassified"


def infer_feature_kind(col: str, series: pd.Series) -> str:
    """Classify the analytical type of a feature (Identifier, Numerical, Categorical, etc.)."""
    if col == "SEQN":
        return "Identifier"
    if col in {"WTDRD1", "WTDR2D"}:
        return "Survey Weight (Numeric)"
    if col in DIETARY_ADMIN_WEIGHT_COLS:
        return "Survey Metadata / Admin"
    if col in {"SLQ300", "SLQ310", "SLQ320", "SLQ330"}:
        return "Time String (HH:MM)"
    if col == "Sleep_Estimate_Contains_Censored_Value":
        return "Boolean Flag"
    if col in CATEGORICAL_CODED_COLS:
        return "Categorical"
    if col.startswith(BINARY_CODED_PREFIXES) and not col.endswith("Q") and col != "MCQ195":
        return "Binary / Categorical"
    if pd.api.types.is_numeric_dtype(series):
        return "Numerical"
    return "Categorical"


def analyze_redundancy_and_leakage(col: str) -> tuple[str, str, str]:
    """
    Identify potential redundancy, collinearity, or data leakage risks
    for a personalized lifestyle recommendation system.
    Returns (redundancy_note, leakage_flag, leakage_note).
    """
    redundancy = "None"
    leakage_flag = "No"
    leakage_note = "None"

    if col == "SEQN":
        leakage_flag = "Yes (Identifier)"
        leakage_note = "Unique participant ID; must never be used as a model predictor."
    elif col in {"WTDRD1", "WTDR2D"}:
        leakage_flag = "Yes (Survey Weight)"
        leakage_note = "NHANES complex sample weight; not a user-level lifestyle feature."
    elif col in {"DR1DRSTZ", "DR2DRSTZ"}:
        leakage_flag = "Yes (Filtering Artifact)"
        leakage_note = "Constant (=1) because dataset was pre-filtered to reliable recalls."
    elif col == "Available_Condition_Responses":
        leakage_flag = "Caution (Missingness Proxy)"
        leakage_note = "Counts answered MCQ160* items; reflects survey completeness rather than health."
    elif col == "Sleep_Estimate_Contains_Censored_Value":
        leakage_flag = "Caution (Quality Flag)"
        leakage_note = "Data-censoring indicator for SLD012/SLD013 boundary codes (2 or 14)."
    elif col in {"BMXBMI", "BMXWT", "BMXHT"}:
        redundancy = (
            "BMXBMI is deterministically derived from BMXWT / (BMXHT/100)^2"
            if col == "BMXBMI"
            else "Forms deterministic input to BMXBMI"
        )
        leakage_flag = "Target-Dependent"
        leakage_note = (
            "If any future objective predicts BMI/obesity status, anthropometric inputs "
            "cause target leakage; otherwise core user profile inputs for recommendations."
        )
    elif col in {"PAD790Q", "PAD790U", "PAD800", "Moderate_Activity_Weekly"}:
        redundancy = "Intermediate raw/frequency input subsumed by Moderate_Activity_Minutes_Weekly"
    elif col in {"PAD810Q", "PAD810U", "PAD820", "Vigorous_Activity_Weekly"}:
        redundancy = "Intermediate raw/frequency input subsumed by Vigorous_Activity_Minutes_Weekly"
    elif col == "Total_Activity_Minutes_Weekly":
        redundancy = "Linear sum of Moderate_Activity_Minutes_Weekly + Vigorous_Activity_Minutes_Weekly"
    elif col == "Sedentary_Category":
        redundancy = "Binned version of continuous sitting minutes (PAD680)"
    elif col == "Average_Sleep_Hours":
        redundancy = "Weighted mean of SLD012 (weekday) and SLD013 (weekend)"
    elif col == "Sleep_Category":
        redundancy = "Binned version of Average_Sleep_Hours"
    elif col in {"SLQ300", "SLQ310", "SLQ320", "SLQ330"}:
        redundancy = "Raw HH:MM clock strings; duration already captured in SLD012/SLD013"
    elif col == "Reported_Ever_Condition_Count":
        redundancy = "Aggregate count of MCQ160A..MCQ160P binary flags"
    elif col.startswith(("DR1TS0", "DR1TS1", "DR1TM1", "DR1TM2", "DR1TP1", "DR1TP2",
                         "DR2TS0", "DR2TS1", "DR2TM1", "DR2TM2", "DR2TP1", "DR2TP2")):
        redundancy = "Individual fatty-acid subcomponent; sums into TSAT/TMFAT/TPFAT totals"
    elif col.startswith("DR2"):
        redundancy = "Day 2 recall counterpart to Day 1 variable (useful for 2-day mean or variance)"

    return redundancy, leakage_flag, leakage_note


def generate_feature_selection_report(
    integrated: pd.DataFrame,
    col_to_source: dict[str, str],
    output_path: Path,
) -> pd.DataFrame:
    """
    Analyze all integrated features without dropping any column and save
    Feature_selection_report.csv.
    """
    print("\n[Step 4] Running feature selection analysis on all integrated columns...")
    xpt_descriptions = load_raw_xpt_descriptions()
    total_rows = len(integrated)

    rows = []
    for col in integrated.columns:
        series = integrated[col]
        source_ds = col_to_source[col]
        category = classify_feature_category(col, source_ds)
        description = xpt_descriptions.get(
            col, ENGINEERED_DESCRIPTIONS.get(col, "NHANES variable")
        )
        dtype_str = str(series.dtype)
        feature_kind = infer_feature_kind(col, series)

        miss_cnt = int(series.isna().sum())
        miss_pct = round((miss_cnt / total_rows) * 100.0, 2)
        nuniq = int(series.nunique(dropna=True))

        # Check variation on non-null values
        zero_or_low_var = "No"
        if nuniq <= 1:
            zero_or_low_var = "Yes (Zero Variance)"
        elif nuniq == 2:
            top_freq = series.value_counts(normalize=True, dropna=True).iloc[0]
            if top_freq >= 0.99:
                zero_or_low_var = "Yes (Near-Zero Variance >=99%)"

        excessive_missing = (
            "Yes" if miss_pct > EXCESSIVE_MISSING_THRESHOLD_PCT else "No"
        )

        redundancy_note, leakage_flag, leakage_note = analyze_redundancy_and_leakage(col)

        # Relevance & ML Consideration decision
        if col == "SEQN":
            relevant = "No (Identifier)"
            consider_ml = "No"
            reason = "Participant identifier only; exclude from ML features."
        elif col in DIETARY_ADMIN_WEIGHT_COLS:
            relevant = "No (Survey Admin/Weight)"
            consider_ml = "No"
            reason = "Interview metadata, recall status, or survey weight rather than lifestyle factor."
        elif nuniq <= 1:
            relevant = "Low (Constant)"
            consider_ml = "No"
            reason = (
                "Zero variance across non-missing records (e.g., skip-pattern affirmative-only "
                "indicator or pre-filtered constant)."
            )
        elif miss_pct > EXCESSIVE_MISSING_THRESHOLD_PCT:
            relevant = "Low/Conditional (Skip Pattern)"
            consider_ml = "No"
            reason = (
                f"Excessive missingness ({miss_pct:.2f}% > {EXCESSIVE_MISSING_THRESHOLD_PCT:.0f}%) "
                "due to questionnaire skip patterns; retain in dataset but exclude from primary features."
            )
        elif col in {"SLQ300", "SLQ310", "SLQ320", "SLQ330"}:
            relevant = "Conditional (Needs Time Parsing)"
            consider_ml = "Conditional"
            reason = (
                "Raw HH:MM string; requires circular/time parsing for sleep-timing features, "
                "while duration is already captured by SLD012/SLD013."
            )
        elif col in {"Available_Condition_Responses", "Sleep_Estimate_Contains_Censored_Value"}:
            relevant = "No (Quality/Completeness Flag)"
            consider_ml = "No"
            reason = "Data-quality / response-completeness indicator; useful for filtering, not lifestyle advice."
        elif col in {"PAD790Q", "PAD790U", "PAD800", "PAD810Q", "PAD810U", "PAD820",
                     "Moderate_Activity_Weekly", "Vigorous_Activity_Weekly"}:
            relevant = "Yes (Raw/Intermediate)"
            consider_ml = "Conditional"
            reason = (
                "Subsumed by engineered weekly duration features "
                "(Moderate/Vigorous_Activity_Minutes_Weekly); avoid duplicate inclusion."
            )
        elif redundancy_note != "None":
            relevant = "Yes"
            consider_ml = "Conditional"
            reason = (
                f"Clinically relevant, but exhibits collinearity/redundancy ({redundancy_note}); "
                "select either summary or component representation during modeling."
            )
        else:
            relevant = "Yes"
            consider_ml = "Yes"
            if source_ds in {"DR1TOT_L_reliable.csv", "DR2TOT_L_reliable.csv"}:
                reason = (
                    f"Core dietary intake/behavior variable ({miss_pct:.2f}% missing reflects "
                    "non-participation in recall, not zero intake)."
                )
            else:
                reason = "Core lifestyle, demographic, body-measurement, or medical variable for recommendations."

        rows.append(
            {
                "Column_Name": col,
                "Source_Dataset": source_ds,
                "Category": category,
                "Description": description,
                "Data_Type": dtype_str,
                "Feature_Kind": feature_kind,
                "Missing_Count": miss_cnt,
                "Missing_Percentage": miss_pct,
                "Unique_Values": nuniq,
                "Relevant_to_Recommendation": relevant,
                "Excessive_Missing_Flag": excessive_missing,
                "Low_or_Zero_Variation_Flag": zero_or_low_var,
                "Redundancy_Notes": redundancy_note,
                "Data_Leakage_or_ID_Flag": leakage_flag,
                "Leakage_Notes": leakage_note,
                "Consider_for_ML": consider_ml,
                "Recommendation_Reason": reason,
            }
        )

    report_df = pd.DataFrame(rows)
    report_df.to_csv(output_path, index=False)

    print(f"  - Analyzed {len(report_df)} features across 7 categories.")
    print("  - Recommendation breakdown (Consider_for_ML):")
    for k, v in report_df["Consider_for_ML"].value_counts().items():
        print(f"      {k}: {v}")
    print(f"  - Saved feature selection report: {output_path}")

    return report_df


# ==============================================================================
# 6. PARTICIPANT-LEVEL 80:20 TRAIN-TEST SPLIT
# ==============================================================================

def split_train_test_by_participant(
    integrated: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """
    Split the integrated dataset 80:20 at the participant (SEQN) level
    with random_state=42. Does not fit any transformers or invent a target.
    """
    print("\n[Step 5] Splitting integrated dataset into 80% Training and 20% Testing...")

    train_df, test_df = train_test_split(
        integrated,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        shuffle=True,
    )

    train_df = train_df.reset_index(drop=True)
    test_df = test_df.reset_index(drop=True)

    train_ids = set(train_df["SEQN"])
    test_ids = set(test_df["SEQN"])
    base_ids = set(integrated["SEQN"])

    overlap = len(train_ids & test_ids)
    train_dup = int(train_df["SEQN"].duplicated().sum())
    test_dup = int(test_df["SEQN"].duplicated().sum())
    union_matches = (train_ids | test_ids) == base_ids

    if overlap != 0 or train_dup != 0 or test_dup != 0 or not union_matches:
        raise AssertionError(
            "Train-test split integrity failed: "
            f"overlap={overlap}, train_dup={train_dup}, test_dup={test_dup}, "
            f"union_matches={union_matches}"
        )

    split_checks = {
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "train_pct": (len(train_df) / len(integrated)) * 100.0,
        "test_pct": (len(test_df) / len(integrated)) * 100.0,
        "seqn_overlap": overlap,
        "train_dup_seqn": train_dup,
        "test_dup_seqn": test_dup,
        "union_matches_base": union_matches,
    }

    print(
        f"  - Training dataset shape: {train_df.shape} ({split_checks['train_pct']:.2f}%)"
    )
    print(
        f"  - Testing dataset shape:  {test_df.shape} ({split_checks['test_pct']:.2f}%)"
    )
    print(
        f"  - SEQN overlap={overlap}, train_dup={train_dup}, "
        f"test_dup={test_dup}, union_matches={union_matches}"
    )

    return train_df, test_df, split_checks


# ==============================================================================
# 7. MAIN EXECUTION PIPELINE
# ==============================================================================

def main() -> int:
    print("=" * 75)
    print("STAGE 13: NHANES INTEGRATION, FEATURE ANALYSIS & 80:20 TRAIN-TEST SPLIT")
    print("=" * 75)

    try:
        verify_input_and_output_paths()
        datasets, pre_merge_stats = load_all_datasets()
        integrated, merge_logs, dietary_overlap_info, col_to_source = integrate_datasets(
            datasets
        )
        validation_checks = validate_integration(
            integrated, datasets[BASE_DATASET_NAME]
        )

        generate_feature_selection_report(
            integrated, col_to_source, OUTPUT_FILES["feature_report"]
        )

        train_df, test_df, split_checks = split_train_test_by_participant(integrated)

        print("\n[Step 6] Saving output datasets and integration report...")
        integrated.to_csv(OUTPUT_FILES["integrated"], index=False)
        print(f"  - Saved: {OUTPUT_FILES['integrated']}")

        train_df.to_csv(OUTPUT_FILES["train"], index=False)
        print(f"  - Saved: {OUTPUT_FILES['train']}")

        test_df.to_csv(OUTPUT_FILES["test"], index=False)
        print(f"  - Saved: {OUTPUT_FILES['test']}")

        write_integration_report(
            OUTPUT_FILES["integration_report"],
            pre_merge_stats,
            merge_logs,
            dietary_overlap_info,
            validation_checks,
            integrated,
            train_df,
            test_df,
            split_checks,
        )

        print("\n" + "=" * 75)
        print("STAGE 13 COMPLETED SUCCESSFULLY!")
        print("=" * 75)
        return 0

    except Exception as exc:
        print(f"\n[ERROR] Stage 13 failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
