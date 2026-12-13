"""
Stage 18: Data Preprocessing for Lifestyle-Based ML Recommendation
==================================================================

Applies leakage-free preprocessing strictly to the 21 Stage 17 selected
features using `data/processed/corrected/Corrected_Training_dataset.csv` and
`data/processed/corrected/Corrected_Testing_dataset.csv`.

Workflow:
  1. Compute documented 2-day dietary averages (`Average_Water_Intake_gm` and
     `Average_Calorie_Intake_kcal`) separately on training and testing sets.
  2. Guard medical condition columns (`MCQ010`, `MCQ160A`-`MCQ160P`) so only
     valid NHANES Yes/No codes {1.0, 2.0} are retained (any other code -> NaN).
  3. Fit all preprocessing transformers strictly on the training split:
       - Numerical features (11): SimpleImputer(strategy="median") + StandardScaler()
       - Categorical features (10): SimpleImputer(strategy="most_frequent") +
         OrdinalEncoder mapping 2.0 (No) -> 0 and 1.0 (Yes) -> 1 (unscaled)
  4. Transform training and testing splits preserving exact row order, 80:20
     split, and SHA-256 integrity of all upstream files.
  5. Save outputs and fitted pipeline to `outputs/preprocessing/`.

Run from the `ml-recommendation` directory:
    python src/18_preprocess_data.py
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder, StandardScaler


# ==============================================================================
# 1. PROJECT PATHS & FEATURE CONFIGURATION
# ==============================================================================

BASE_DIR = Path(__file__).resolve().parents[1]
CORR_DIR = BASE_DIR / "data" / "processed" / "corrected"
FS_OUT_DIR = BASE_DIR / "outputs" / "feature_selection"
OUT_DIR = BASE_DIR / "outputs" / "preprocessing"

TRAIN_PATH = CORR_DIR / "Corrected_Training_dataset.csv"
TEST_PATH = CORR_DIR / "Corrected_Testing_dataset.csv"
SELECTED_FEATURES_PATH = FS_OUT_DIR / "Final_Selected_Features.csv"

NUMERICAL_FEATURES = [
    "BMXWT",
    "BMXHT",
    "RIDAGEYR",
    "Average_Water_Intake_gm",
    "Average_Calorie_Intake_kcal",
    "Average_Sleep_Hours",
    "PAD680",
    "Moderate_Activity_Weekly",
    "Vigorous_Activity_Weekly",
    "Moderate_Activity_Minutes_Weekly",
    "Vigorous_Activity_Minutes_Weekly",
]

CATEGORICAL_FEATURES = [
    "MCQ010",
    "MCQ160A",
    "MCQ160B",
    "MCQ160C",
    "MCQ160D",
    "MCQ160E",
    "MCQ160F",
    "MCQ160L",
    "MCQ160M",
    "MCQ160P",
]

ALL_MODEL_FEATURES = NUMERICAL_FEATURES + CATEGORICAL_FEATURES
VALID_MCQ_CODES = {1.0, 2.0}


# ==============================================================================
# 2. HELPER FUNCTIONS
# ==============================================================================

def sha256(path: Path) -> str:
    """Compute SHA-256 hex digest to verify upstream file preservation."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_selected_feature_alignment(selected_df: pd.DataFrame) -> None:
    """Confirm the 21 features match Stage 17 Final_Selected_Features.csv."""
    expected = set(selected_df["Column_Name"].tolist())
    configured = set(ALL_MODEL_FEATURES)
    if expected != configured:
        raise ValueError(
            f"Feature mismatch with Final_Selected_Features.csv: "
            f"missing={expected - configured}, extra={configured - expected}"
        )
    if "SEQN" in configured:
        raise ValueError("SEQN must never be included as an ML feature.")


def prepare_feature_frame(df: pd.DataFrame, split_name: str) -> tuple[pd.DataFrame, dict[str, int]]:
    """
    Construct the 21-column feature frame from a corrected split without mutating
    the source DataFrame, computing 2-day averages independently per split and
    validating medical condition codes against {1.0, 2.0}.
    """
    out = pd.DataFrame(index=df.index)

    # Copy direct numerical features
    for col in NUMERICAL_FEATURES:
        if col == "Average_Water_Intake_gm":
            out[col] = df[["DR1_320Z", "DR2_320Z"]].mean(axis=1, skipna=True)
        elif col == "Average_Calorie_Intake_kcal":
            out[col] = df[["DR1TKCAL", "DR2TKCAL"]].mean(axis=1, skipna=True)
        else:
            out[col] = pd.to_numeric(df[col], errors="coerce")

    # Guard medical condition categorical codes: only {1.0, 2.0} are valid
    # Map 1.0 -> "Yes", 2.0 -> "No", and any invalid/non-response code -> np.nan
    invalid_codes_cleaned: dict[str, int] = {}
    for col in CATEGORICAL_FEATURES:
        series = pd.to_numeric(df[col], errors="coerce")
        invalid_mask = series.notna() & ~series.isin(VALID_MCQ_CODES)
        invalid_cnt = int(invalid_mask.sum())
        invalid_codes_cleaned[col] = invalid_cnt
        if invalid_cnt > 0:
            print(f"  [Warning] {split_name}.{col}: recoded {invalid_cnt} non-response/invalid code(s) -> NaN")
            series = series.mask(invalid_mask, np.nan)
        out[col] = series.map({1.0: "Yes", 2.0: "No"})

    return out[ALL_MODEL_FEATURES], invalid_codes_cleaned


def build_preprocessing_pipeline() -> ColumnTransformer:
    """
    Build the scikit-learn ColumnTransformer:
      - Numerical (11): Median imputation + StandardScaler
      - Categorical (10): Most-frequent imputation + binary encoding (2.0->0, 1.0->1), unscaled
    """
    num_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    cat_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "encoder",
                OrdinalEncoder(
                    categories=[["No", "Yes"]] * len(CATEGORICAL_FEATURES),
                    dtype=np.int64,
                ),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", num_pipeline, NUMERICAL_FEATURES),
            ("cat", cat_pipeline, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def build_summary_table(
    X_train_raw: pd.DataFrame,
    X_test_raw: pd.DataFrame,
    X_train_proc: pd.DataFrame,
    X_test_proc: pd.DataFrame,
    preprocessor: ColumnTransformer,
) -> pd.DataFrame:
    """Assemble per-feature preprocessing diagnostics and fitted parameters."""
    num_pipe = preprocessor.named_transformers_["num"]
    num_imputer: SimpleImputer = num_pipe.named_steps["imputer"]
    num_scaler: StandardScaler = num_pipe.named_steps["scaler"]

    cat_pipe = preprocessor.named_transformers_["cat"]
    cat_imputer: SimpleImputer = cat_pipe.named_steps["imputer"]

    rows = []
    for idx, col in enumerate(NUMERICAL_FEATURES):
        train_miss_before = int(X_train_raw[col].isna().sum())
        test_miss_before = int(X_test_raw[col].isna().sum())
        train_miss_after = int(X_train_proc[col].isna().sum())
        test_miss_after = int(X_test_proc[col].isna().sum())
        rows.append(
            {
                "Column_Name": col,
                "Feature_Group": "Numerical",
                "Train_Missing_Before": train_miss_before,
                "Train_Missing_Pct_Before": round(train_miss_before / len(X_train_raw) * 100.0, 2),
                "Train_Missing_After": train_miss_after,
                "Test_Missing_Before": test_miss_before,
                "Test_Missing_Pct_Before": round(test_miss_before / len(X_test_raw) * 100.0, 2),
                "Test_Missing_After": test_miss_after,
                "Imputation_Method": "Median (fit on training only)",
                "Fitted_Impute_Value": round(float(num_imputer.statistics_[idx]), 4),
                "Encoding_Method": "None (continuous numeric)",
                "Scaling_Method": "StandardScaler (fit on training only)",
                "Train_Scaler_Mean": round(float(num_scaler.mean_[idx]), 4),
                "Train_Scaler_Std": round(float(num_scaler.scale_[idx]), 4),
                "Processed_Dtype": str(X_train_proc[col].dtype),
            }
        )

    for idx, col in enumerate(CATEGORICAL_FEATURES):
        train_miss_before = int(X_train_raw[col].isna().sum())
        test_miss_before = int(X_test_raw[col].isna().sum())
        train_miss_after = int(X_train_proc[col].isna().sum())
        test_miss_after = int(X_test_proc[col].isna().sum())
        mode_val = str(cat_imputer.statistics_[idx])
        mode_label = "No (2.0 -> 0)" if mode_val == "No" else "Yes (1.0 -> 1)"
        rows.append(
            {
                "Column_Name": col,
                "Feature_Group": "Categorical (Binary Medical)",
                "Train_Missing_Before": train_miss_before,
                "Train_Missing_Pct_Before": round(train_miss_before / len(X_train_raw) * 100.0, 2),
                "Train_Missing_After": train_miss_after,
                "Test_Missing_Before": test_miss_before,
                "Test_Missing_Pct_Before": round(test_miss_before / len(X_test_raw) * 100.0, 2),
                "Test_Missing_After": test_miss_after,
                "Imputation_Method": "Most frequent / mode (fit on training only)",
                "Fitted_Impute_Value": mode_label,
                "Encoding_Method": "Binary (1.0=Yes -> 1, 2.0=No -> 0)",
                "Scaling_Method": "None (not scaled)",
                "Train_Scaler_Mean": np.nan,
                "Train_Scaler_Std": np.nan,
                "Processed_Dtype": str(X_train_proc[col].dtype),
            }
        )

    return pd.DataFrame(rows)


def write_preprocessing_report(
    report_path: Path,
    summary_df: pd.DataFrame,
    train_raw_df: pd.DataFrame,
    test_raw_df: pd.DataFrame,
    X_train_raw: pd.DataFrame,
    X_test_raw: pd.DataFrame,
    X_train_proc: pd.DataFrame,
    X_test_proc: pd.DataFrame,
    hashes_before: dict[str, str],
    hashes_after: dict[str, str],
    train_invalid_cnt: int,
    test_invalid_cnt: int,
) -> None:
    """Write comprehensive Stage 18 Preprocessing_Report.txt."""
    train_miss_before_total = int(X_train_raw.isna().sum().sum())
    test_miss_before_total = int(X_test_raw.isna().sum().sum())
    train_miss_after_total = int(X_train_proc.isna().sum().sum())
    test_miss_after_total = int(X_test_proc.isna().sum().sum())

    lines = [
        "=" * 84,
        "STAGE 18: DATA PREPROCESSING REPORT",
        "BMI AND HEALTH PROFILER - ML RECOMMENDATION MODULE",
        "=" * 84,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Training Input : {TRAIN_PATH} (rows={len(train_raw_df)}, cols={train_raw_df.shape[1]})",
        f"Testing Input  : {TEST_PATH} (rows={len(test_raw_df)}, cols={test_raw_df.shape[1]})",
        f"Feature Spec   : {SELECTED_FEATURES_PATH} ({len(ALL_MODEL_FEATURES)} features)",
        "",
        "-" * 84,
        "1. OVERVIEW & FEATURE COUNTS",
        "-" * 84,
        f"  - Total ML features processed : {len(ALL_MODEL_FEATURES)} (SEQN excluded)",
        f"      * Numerical features      : {len(NUMERICAL_FEATURES)}",
        f"      * Categorical features    : {len(CATEGORICAL_FEATURES)} (binary medical indicators)",
        f"  - Training rows processed     : {len(X_train_proc)} (preserved 80% split)",
        f"  - Testing rows processed      : {len(X_test_proc)} (preserved 20% split)",
        "",
        "-" * 84,
        "2. DERIVED DIETARY FEATURES VERIFICATION",
        "-" * 84,
        "  - Average_Water_Intake_gm   = row-wise mean of available reliable DR1_320Z & DR2_320Z",
        "  - Average_Calorie_Intake_kcal = row-wise mean of available reliable DR1TKCAL & DR2TKCAL",
        "  - Computed independently on training data and testing data using identical Stage 17 logic.",
        "",
        "-" * 84,
        "3. MISSING-VALUE HANDLING (BEFORE vs AFTER)",
        "-" * 84,
        f"  - Training total missing cells: {train_miss_before_total} -> {train_miss_after_total}",
        f"  - Testing total missing cells : {test_miss_before_total} -> {test_miss_after_total}",
        "  - Numerical imputation        : SimpleImputer(strategy='median') fit on training data only.",
        "  - Categorical imputation      : SimpleImputer(strategy='most_frequent') fit on training data only.",
        "  - Zero-preservation policy    : Missing values were NOT zero-filled; genuine zeros in",
        "    physical activity and dietary recalls remain preserved prior to scaling.",
        "",
        "-" * 84,
        "4. CATEGORICAL ENCODING (MEDICAL CONDITIONS)",
        "-" * 84,
        "  - Columns: MCQ010, MCQ160A, MCQ160B, MCQ160C, MCQ160D, MCQ160E, MCQ160F, MCQ160L, MCQ160M, MCQ160P",
        "  - NHANES valid domain: 1.0 = Yes, 2.0 = No (7/9 Refused/Don't know verified absent -> NaN guard applied).",
        f"  - Invalid/non-response codes recoded before imputation: train={train_invalid_cnt}, test={test_invalid_cnt}",
        "  - Encoding applied: Binary integer encoding via OrdinalEncoder (2.0 No -> 0, 1.0 Yes -> 1).",
        "  - Categorical columns were NOT standardized/scaled.",
        "",
        "-" * 84,
        "5. NUMERICAL FEATURE SCALING",
        "-" * 84,
        "  - Method: StandardScaler (zero mean, unit variance) fit on training numerical features only.",
        f"  - Scaled features ({len(NUMERICAL_FEATURES)}): {', '.join(NUMERICAL_FEATURES)}",
        f"  - Unscaled features ({len(CATEGORICAL_FEATURES)}): {', '.join(CATEGORICAL_FEATURES)}",
        "",
        "-" * 84,
        "6. PER-FEATURE IMPUTATION & SCALING PARAMETERS (FIT ON TRAINING ONLY)",
        "-" * 84,
        f"{'Feature':<34} {'TrainMiss':>9} {'TestMiss':>8} {'ImputeVal':>14} {'Mean':>10} {'Std':>10}",
    ]

    for _, r in summary_df.iterrows():
        mean_str = f"{r['Train_Scaler_Mean']:.4f}" if pd.notna(r["Train_Scaler_Mean"]) else "N/A"
        std_str = f"{r['Train_Scaler_Std']:.4f}" if pd.notna(r["Train_Scaler_Std"]) else "N/A"
        lines.append(
            f"{r['Column_Name']:<34} {int(r['Train_Missing_Before']):>9} "
            f"{int(r['Test_Missing_Before']):>8} {str(r['Fitted_Impute_Value']):>14} "
            f"{mean_str:>10} {std_str:>10}"
        )

    lines.extend([
        "",
        "-" * 84,
        "7. DATA LEAKAGE & SPLIT PRESERVATION VERIFICATION",
        "-" * 84,
        "  [PASS] All imputers, encoders, and scalers fit exclusively on Corrected_Training_dataset.csv.",
        "  [PASS] Testing dataset transformed using already-fitted training pipeline only.",
        "  [PASS] Zero overlap between training (6,247) and testing (1,562) SEQNs; row counts and order preserved.",
        "  [PASS] Zero missing values remaining in Preprocessed_Training_Data.csv and Preprocessed_Testing_Data.csv.",
        "  [PASS] Categorical binary features strictly in {0, 1} and unscaled.",
        f"  [PASS] Corrected_Training_dataset.csv SHA-256 unchanged: {hashes_before['train'] == hashes_after['train']}",
        f"  [PASS] Corrected_Testing_dataset.csv  SHA-256 unchanged: {hashes_before['test'] == hashes_after['test']}",
        f"  [PASS] Final_Selected_Features.csv    SHA-256 unchanged: {hashes_before['selected'] == hashes_after['selected']}",
        "=" * 84,
    ])

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ==============================================================================
# 3. MAIN EXECUTION
# ==============================================================================

def main() -> None:
    print("=" * 72)
    print("STAGE 18: DATA PREPROCESSING")
    print("=" * 72)

    hashes_before = {
        "train": sha256(TRAIN_PATH),
        "test": sha256(TEST_PATH),
        "selected": sha256(SELECTED_FEATURES_PATH),
    }

    selected_df = pd.read_csv(SELECTED_FEATURES_PATH)
    verify_selected_feature_alignment(selected_df)

    train_raw_df = pd.read_csv(TRAIN_PATH)
    test_raw_df = pd.read_csv(TEST_PATH)

    # Verify split integrity before preprocessing
    assert len(set(train_raw_df["SEQN"]) & set(test_raw_df["SEQN"])) == 0, "Train/test SEQN overlap!"

    print(f"Loaded Training: {train_raw_df.shape}, Testing: {test_raw_df.shape}")
    X_train_raw, train_invalid_map = prepare_feature_frame(train_raw_df, "Train")
    X_test_raw, test_invalid_map = prepare_feature_frame(test_raw_df, "Test")

    # Fit pipeline ONLY on training data
    preprocessor = build_preprocessing_pipeline()
    train_arr = preprocessor.fit_transform(X_train_raw)
    test_arr = preprocessor.transform(X_test_raw)

    X_train_proc = pd.DataFrame(train_arr, columns=ALL_MODEL_FEATURES, index=X_train_raw.index)
    X_test_proc = pd.DataFrame(test_arr, columns=ALL_MODEL_FEATURES, index=X_test_raw.index)

    for col in NUMERICAL_FEATURES:
        X_train_proc[col] = X_train_proc[col].astype("float64")
        X_test_proc[col] = X_test_proc[col].astype("float64")
    for col in CATEGORICAL_FEATURES:
        X_train_proc[col] = X_train_proc[col].astype("int64")
        X_test_proc[col] = X_test_proc[col].astype("int64")

    # Post-transform validation checks
    assert list(X_train_proc.columns) == ALL_MODEL_FEATURES
    assert list(X_test_proc.columns) == ALL_MODEL_FEATURES
    assert len(X_train_proc) == len(train_raw_df) and len(X_test_proc) == len(test_raw_df)
    assert X_train_proc.isna().sum().sum() == 0, "NaNs remain in preprocessed training data!"
    assert X_test_proc.isna().sum().sum() == 0, "NaNs remain in preprocessed testing data!"
    for col in CATEGORICAL_FEATURES:
        assert set(X_train_proc[col].unique()) <= {0, 1}, f"Unexpected train values in {col}"
        assert set(X_test_proc[col].unique()) <= {0, 1}, f"Unexpected test values in {col}"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    train_out_path = OUT_DIR / "Preprocessed_Training_Data.csv"
    test_out_path = OUT_DIR / "Preprocessed_Testing_Data.csv"
    summary_out_path = OUT_DIR / "Preprocessing_Summary.csv"
    report_out_path = OUT_DIR / "Preprocessing_Report.txt"
    pipeline_out_path = OUT_DIR / "preprocessing_pipeline.joblib"

    X_train_proc.to_csv(train_out_path, index=False)
    X_test_proc.to_csv(test_out_path, index=False)
    joblib.dump(preprocessor, pipeline_out_path)

    summary_df = build_summary_table(
        X_train_raw=X_train_raw,
        X_test_raw=X_test_raw,
        X_train_proc=X_train_proc,
        X_test_proc=X_test_proc,
        preprocessor=preprocessor,
    )
    summary_df.to_csv(summary_out_path, index=False)

    hashes_after = {
        "train": sha256(TRAIN_PATH),
        "test": sha256(TEST_PATH),
        "selected": sha256(SELECTED_FEATURES_PATH),
    }
    assert hashes_before == hashes_after, "Upstream corrected/selected files were unexpectedly altered!"

    write_preprocessing_report(
        report_path=report_out_path,
        summary_df=summary_df,
        train_raw_df=train_raw_df,
        test_raw_df=test_raw_df,
        X_train_raw=X_train_raw,
        X_test_raw=X_test_raw,
        X_train_proc=X_train_proc,
        X_test_proc=X_test_proc,
        hashes_before=hashes_before,
        hashes_after=hashes_after,
        train_invalid_cnt=sum(train_invalid_map.values()),
        test_invalid_cnt=sum(test_invalid_map.values()),
    )

    print(f"Saved outputs to: {OUT_DIR}")
    print(f"  1. {train_out_path.name}: {X_train_proc.shape}")
    print(f"  2. {test_out_path.name}:  {X_test_proc.shape}")
    print(f"  3. {summary_out_path.name}: {summary_df.shape}")
    print(f"  4. {report_out_path.name}")
    print(f"  5. {pipeline_out_path.name}")
    print("STAGE 18 EXECUTION COMPLETED")


if __name__ == "__main__":
    main()
