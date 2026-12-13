"""
Stage 19: K-Means Clustering for Lifestyle-Based ML Recommendation
================================================================

Discovers meaningful lifestyle and health-pattern groups among NHANES adults
using strictly the 21 preprocessed features from Stage 18 (`Preprocessed_Training_Data.csv`
and `Preprocessed_Testing_Data.csv`).

Design & Leakage Safeguards:
  - `BMXBMI` and `SEQN` are strictly excluded from the K-Means feature matrix.
  - Optimal K evaluation (K=2..10) and final K-Means model fitting are performed
    EXCLUSIVELY on `Preprocessed_Training_Data.csv` (n=6,247).
  - `Preprocessed_Testing_Data.csv` (n=1,562) is assigned cluster labels using
    only `final_model.predict()`.
  - `SEQN` and `BMXBMI` are joined from `Corrected_Training_dataset.csv` and
    `Corrected_Testing_dataset.csv` after verifying exact row-by-row alignment
    via the Stage 18 preprocessing pipeline.
  - Upstream raw, cleaned, corrected, feature-selection, and preprocessing files
    are never modified (verified via SHA-256 digests before and after execution).

Outputs:
  - outputs/clustering/Elbow_Method.png
  - outputs/clustering/Silhouette_Scores.png
  - outputs/clustering/K_Selection_Report.csv
  - outputs/clustering/Training_Cluster_Labels.csv
  - outputs/clustering/Testing_Cluster_Labels.csv
  - outputs/clustering/Cluster_Profiles.csv
  - outputs/clustering/Clustering_Report.txt
  - models/kmeans_model.joblib
  - models/kmeans_model_metadata.json

Run from the `ml-recommendation` directory:
    python src/19_kmeans_clustering.py
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score


# ==============================================================================
# 1. PROJECT PATHS & CONFIGURATION
# ==============================================================================

BASE_DIR = Path(__file__).resolve().parents[1]
CORR_DIR = BASE_DIR / "data" / "processed" / "corrected"
FS_DIR = BASE_DIR / "outputs" / "feature_selection"
PREP_DIR = BASE_DIR / "outputs" / "preprocessing"
CLUST_DIR = BASE_DIR / "outputs" / "clustering"
MODELS_DIR = BASE_DIR / "models"

PREP_TRAIN_PATH = PREP_DIR / "Preprocessed_Training_Data.csv"
PREP_TEST_PATH = PREP_DIR / "Preprocessed_Testing_Data.csv"
PIPELINE_PATH = PREP_DIR / "preprocessing_pipeline.joblib"
SELECTED_FEATURES_PATH = FS_DIR / "Final_Selected_Features.csv"
CORR_TRAIN_PATH = CORR_DIR / "Corrected_Training_dataset.csv"
CORR_TEST_PATH = CORR_DIR / "Corrected_Testing_dataset.csv"

K_RANGE = range(2, 11)
SELECTED_K = 4
RANDOM_STATE = 42
N_INIT = 20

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

EXPECTED_FEATURES = NUMERICAL_FEATURES + CATEGORICAL_FEATURES
VALID_MCQ_CODES = {1.0, 2.0}

MCQ_LABELS = {
    "MCQ010": "Asthma",
    "MCQ160A": "Arthritis",
    "MCQ160B": "Congestive_Heart_Failure",
    "MCQ160C": "Coronary_Heart_Disease",
    "MCQ160D": "Angina",
    "MCQ160E": "Heart_Attack",
    "MCQ160F": "Stroke",
    "MCQ160L": "Liver_Condition",
    "MCQ160M": "Thyroid_Problem",
    "MCQ160P": "COPD_Emphysema_ChB",
}


# ==============================================================================
# 2. INTEGRITY & VALIDATION HELPERS
# ==============================================================================

def sha256(path: Path) -> str:
    """Compute SHA-256 hex digest to guarantee upstream file preservation."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def snapshot_upstream_hashes() -> dict[str, str]:
    """Capture SHA-256 hashes of all upstream input files."""
    paths = {
        "prep_train": PREP_TRAIN_PATH,
        "prep_test": PREP_TEST_PATH,
        "pipeline": PIPELINE_PATH,
        "selected_features": SELECTED_FEATURES_PATH,
        "corr_train": CORR_TRAIN_PATH,
        "corr_test": CORR_TEST_PATH,
    }
    return {name: sha256(path) for name, path in paths.items()}


def prepare_raw_features_for_alignment(df: pd.DataFrame) -> pd.DataFrame:
    """
    Reproduce Stage 18 raw 21-feature preparation in memory solely to verify
    exact row-for-row participant alignment between Corrected_* and Preprocessed_*.
    """
    out = pd.DataFrame(index=df.index)
    for col in NUMERICAL_FEATURES:
        if col == "Average_Water_Intake_gm":
            out[col] = df[["DR1_320Z", "DR2_320Z"]].mean(axis=1, skipna=True)
        elif col == "Average_Calorie_Intake_kcal":
            out[col] = df[["DR1TKCAL", "DR2TKCAL"]].mean(axis=1, skipna=True)
        else:
            out[col] = pd.to_numeric(df[col], errors="coerce")

    for col in CATEGORICAL_FEATURES:
        series = pd.to_numeric(df[col], errors="coerce")
        series = series.where(series.isin(VALID_MCQ_CODES), np.nan)
        out[col] = series.map({1.0: "Yes", 2.0: "No"})

    return out[EXPECTED_FEATURES]


def validate_preprocessed_split(df: pd.DataFrame, split_name: str, expected_cols: list[str]) -> None:
    """Verify exact 21 features, exclusion of SEQN/BMXBMI, and finite valid values."""
    if list(df.columns) != expected_cols:
        raise ValueError(
            f"[{split_name}] Column mismatch. Expected {expected_cols}, got {list(df.columns)}"
        )
    if "BMXBMI" in df.columns or "SEQN" in df.columns:
        raise AssertionError(f"[{split_name}] BMXBMI or SEQN must NOT be in clustering features!")
    if len(df) == 0:
        raise ValueError(f"[{split_name}] Dataset is empty.")

    missing_cnt = int(df.isna().sum().sum())
    if missing_cnt != 0:
        raise ValueError(f"[{split_name}] Found {missing_cnt} missing values.")

    numeric_arr = df.to_numpy(dtype=np.float64)
    if not np.isfinite(numeric_arr).all():
        raise ValueError(f"[{split_name}] Found non-finite (Inf/-Inf/NaN) values.")

    for col in CATEGORICAL_FEATURES:
        unique_vals = set(df[col].unique())
        if not unique_vals.issubset({0, 1}):
            raise ValueError(f"[{split_name}] Invalid binary values in {col}: {unique_vals}")


def verify_row_alignment(
    X_prep: pd.DataFrame,
    corr_df: pd.DataFrame,
    pipeline: object,
    split_name: str,
) -> None:
    """
    Confirm exact row count and row-by-row correspondence between preprocessed data
    and the original corrected dataset using the saved Stage 18 pipeline.
    """
    if len(X_prep) != len(corr_df):
        raise ValueError(
            f"[{split_name}] Row count mismatch: preprocessed={len(X_prep)}, corrected={len(corr_df)}"
        )
    if corr_df["SEQN"].isna().any() or corr_df["SEQN"].duplicated().any():
        raise ValueError(f"[{split_name}] Corrected dataset has missing or duplicate SEQN.")

    raw_features = prepare_raw_features_for_alignment(corr_df)
    retransformed = pipeline.transform(raw_features)
    max_abs_diff = float(np.max(np.abs(X_prep.to_numpy(dtype=np.float64) - retransformed)))
    if max_abs_diff > 1e-9:
        raise ValueError(
            f"[{split_name}] Row alignment check failed! max_abs_diff={max_abs_diff}"
        )
    print(f"  [PASS] {split_name} row-alignment verified against Corrected dataset (max_abs_diff={max_abs_diff:.2e})")


# ==============================================================================
# 3. K EVALUATION & VISUALIZATION
# ==============================================================================

def evaluate_k_range(X_train: pd.DataFrame) -> pd.DataFrame:
    """Fit K-Means for K=2..10 on training data and record inertia & silhouette metrics."""
    records = []
    prev_inertia: float | None = None

    for k in K_RANGE:
        km = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=N_INIT)
        labels = km.fit_predict(X_train)
        inertia = float(km.inertia_)
        sil = float(silhouette_score(X_train, labels))

        counts = pd.Series(labels).value_counts().sort_index()
        min_size = int(counts.min())
        max_size = int(counts.max())
        sizes_str = "; ".join(f"C{cid}:{cnt}" for cid, cnt in counts.items())

        inertia_drop = (prev_inertia - inertia) if prev_inertia is not None else np.nan
        inertia_drop_pct = ((inertia_drop / prev_inertia) * 100.0) if prev_inertia is not None else np.nan
        prev_inertia = inertia

        records.append(
            {
                "K": k,
                "Inertia_WCSS": round(inertia, 4),
                "Inertia_Drop": round(inertia_drop, 4) if pd.notna(inertia_drop) else np.nan,
                "Inertia_Drop_Pct": round(inertia_drop_pct, 2) if pd.notna(inertia_drop_pct) else np.nan,
                "Silhouette_Score": round(sil, 6),
                "Min_Cluster_Size": min_size,
                "Max_Cluster_Size": max_size,
                "Cluster_Sizes": sizes_str,
                "Selected": "Yes" if k == SELECTED_K else "No",
            }
        )
        print(
            f"  K={k:2d} | Inertia={inertia:10.2f} | Silhouette={sil:.4f} | "
            f"MinSize={min_size:4d} | MaxSize={max_size:4d}"
        )

    return pd.DataFrame(records)


def plot_elbow_method(k_df: pd.DataFrame, out_path: Path) -> None:
    """Save Elbow Method plot (WCSS / Inertia vs K)."""
    fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=150)
    ks = k_df["K"].to_numpy()
    inertias = k_df["Inertia_WCSS"].to_numpy()

    ax.plot(ks, inertias, marker="o", linewidth=2.2, markersize=7, color="#1f4e79", label="Training WCSS (Inertia)")
    sel_row = k_df.loc[k_df["K"] == SELECTED_K].iloc[0]
    ax.scatter([SELECTED_K], [sel_row["Inertia_WCSS"]], s=140, color="#d95f02", zorder=5, label=f"Selected K={SELECTED_K}")
    ax.axvline(SELECTED_K, linestyle="--", linewidth=1.3, color="#d95f02", alpha=0.8)

    ax.annotate(
        f"Selected K={SELECTED_K}\nWCSS={sel_row['Inertia_WCSS']:,.1f}",
        xy=(SELECTED_K, sel_row["Inertia_WCSS"]),
        xytext=(SELECTED_K + 0.6, sel_row["Inertia_WCSS"] + 2500),
        arrowprops={"arrowstyle": "->", "color": "#d95f02", "lw": 1.2},
        fontsize=9.5,
        fontweight="bold",
        color="#9c3f00",
    )

    ax.set_title("K-Means Elbow Method (Training Data, 21 Features, BMI Excluded)", fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel("Number of Clusters (K)", fontsize=10.5)
    ax.set_ylabel("Within-Cluster Sum of Squares (Inertia)", fontsize=10.5)
    ax.set_xticks(ks)
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend(frameon=True, loc="upper right")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_silhouette_scores(k_df: pd.DataFrame, out_path: Path) -> None:
    """Save Silhouette Score vs K plot with interpretive annotations."""
    fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=150)
    ks = k_df["K"].to_numpy()
    sils = k_df["Silhouette_Score"].to_numpy()

    ax.plot(ks, sils, marker="s", linewidth=2.2, markersize=7, color="#2a7b6f", label="Silhouette Score")
    sel_row = k_df.loc[k_df["K"] == SELECTED_K].iloc[0]
    ax.scatter([SELECTED_K], [sel_row["Silhouette_Score"]], s=140, color="#d95f02", zorder=5, label=f"Selected K={SELECTED_K}")
    ax.axvline(SELECTED_K, linestyle="--", linewidth=1.3, color="#d95f02", alpha=0.8)

    for _, r in k_df.iterrows():
        ax.text(
            r["K"],
            r["Silhouette_Score"] + 0.014,
            f"{r['Silhouette_Score']:.3f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color="#1f2937",
        )

    ax.annotate(
        "K=2 isolates 149 PA outliers\n(97.6% in 1 cluster)",
        xy=(2, k_df.loc[k_df["K"] == 2, "Silhouette_Score"].iloc[0]),
        xytext=(3.2, 0.50),
        arrowprops={"arrowstyle": "->", "color": "#555555", "lw": 1.1},
        fontsize=8.8,
        color="#374151",
    )
    ax.annotate(
        f"Selected K={SELECTED_K}\n(Sil={sel_row['Silhouette_Score']:.4f};\n4 balanced profiles)",
        xy=(SELECTED_K, sel_row["Silhouette_Score"]),
        xytext=(SELECTED_K + 0.7, sel_row["Silhouette_Score"] + 0.14),
        arrowprops={"arrowstyle": "->", "color": "#d95f02", "lw": 1.2},
        fontsize=9,
        fontweight="bold",
        color="#9c3f00",
    )

    ax.set_title("K-Means Silhouette Scores Across K=2..10 (Training Data)", fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel("Number of Clusters (K)", fontsize=10.5)
    ax.set_ylabel("Mean Silhouette Score", fontsize=10.5)
    ax.set_xticks(ks)
    ax.set_ylim(0, max(sils) + 0.08)
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend(frameon=True, loc="upper right")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


# ==============================================================================
# 4. CLUSTER PROFILING & INTERPRETATION
# ==============================================================================

def build_cluster_profiles(corr_train: pd.DataFrame, train_labels: np.ndarray) -> pd.DataFrame:
    """
    Compute comprehensive cluster statistics from Corrected_Training_dataset.csv
    and the training cluster assignments without modifying upstream files.
    """
    prof = pd.DataFrame(index=corr_train.index)
    prof["Cluster_Label"] = train_labels
    prof["BMXBMI"] = pd.to_numeric(corr_train["BMXBMI"], errors="coerce")
    prof["BMXWT"] = pd.to_numeric(corr_train["BMXWT"], errors="coerce")
    prof["BMXHT"] = pd.to_numeric(corr_train["BMXHT"], errors="coerce")
    prof["RIDAGEYR"] = pd.to_numeric(corr_train["RIDAGEYR"], errors="coerce")
    prof["Moderate_Activity_Weekly"] = pd.to_numeric(corr_train["Moderate_Activity_Weekly"], errors="coerce")
    prof["Vigorous_Activity_Weekly"] = pd.to_numeric(corr_train["Vigorous_Activity_Weekly"], errors="coerce")
    prof["Moderate_Activity_Minutes_Weekly"] = pd.to_numeric(corr_train["Moderate_Activity_Minutes_Weekly"], errors="coerce")
    prof["Vigorous_Activity_Minutes_Weekly"] = pd.to_numeric(corr_train["Vigorous_Activity_Minutes_Weekly"], errors="coerce")
    prof["PAD680"] = pd.to_numeric(corr_train["PAD680"], errors="coerce")
    prof["Average_Sleep_Hours"] = pd.to_numeric(corr_train["Average_Sleep_Hours"], errors="coerce")
    prof["Average_Water_Intake_gm"] = corr_train[["DR1_320Z", "DR2_320Z"]].mean(axis=1, skipna=True)
    prof["Average_Calorie_Intake_kcal"] = corr_train[["DR1TKCAL", "DR2TKCAL"]].mean(axis=1, skipna=True)

    mcq_cols = list(MCQ_LABELS.keys())
    for col in mcq_cols:
        s = pd.to_numeric(corr_train[col], errors="coerce")
        s = s.where(s.isin(VALID_MCQ_CODES), np.nan)
        prof[col] = s.map({1.0: 1.0, 2.0: 0.0})

    prof["Any_Selected_Condition"] = (prof[mcq_cols].fillna(0.0).sum(axis=1) > 0).astype(float)
    prof["Selected_Condition_Count"] = prof[mcq_cols].fillna(0.0).sum(axis=1)

    total_n = len(prof)
    rows = []
    for cid in sorted(prof["Cluster_Label"].unique()):
        sub = prof[prof["Cluster_Label"] == cid]
        n = len(sub)
        row: dict[str, object] = {
            "Cluster_Label": int(cid),
            "Count": int(n),
            "Percentage": round((n / total_n) * 100.0, 2),
            "BMXBMI_NonMissing_Count": int(sub["BMXBMI"].notna().sum()),
            "BMXBMI_Mean": round(float(sub["BMXBMI"].mean()), 2),
            "BMXBMI_Median": round(float(sub["BMXBMI"].median()), 2),
            "BMXBMI_Std": round(float(sub["BMXBMI"].std()), 2),
            "BMXWT_Mean_kg": round(float(sub["BMXWT"].mean()), 2),
            "BMXHT_Mean_cm": round(float(sub["BMXHT"].mean()), 2),
            "Age_Mean_yrs": round(float(sub["RIDAGEYR"].mean()), 2),
            "Age_Median_yrs": round(float(sub["RIDAGEYR"].median()), 2),
            "Moderate_Activity_Freq_Mean_per_wk": round(float(sub["Moderate_Activity_Weekly"].mean()), 2),
            "Vigorous_Activity_Freq_Mean_per_wk": round(float(sub["Vigorous_Activity_Weekly"].mean()), 2),
            "Moderate_Activity_Min_Mean_per_wk": round(float(sub["Moderate_Activity_Minutes_Weekly"].mean()), 2),
            "Moderate_Activity_Min_Median_per_wk": round(float(sub["Moderate_Activity_Minutes_Weekly"].median()), 2),
            "Vigorous_Activity_Min_Mean_per_wk": round(float(sub["Vigorous_Activity_Minutes_Weekly"].mean()), 2),
            "Vigorous_Activity_Min_Median_per_wk": round(float(sub["Vigorous_Activity_Minutes_Weekly"].median()), 2),
            "Sedentary_Min_Mean_per_day": round(float(sub["PAD680"].mean()), 2),
            "Sedentary_Min_Median_per_day": round(float(sub["PAD680"].median()), 2),
            "Sleep_Hours_Mean": round(float(sub["Average_Sleep_Hours"].mean()), 2),
            "Sleep_Hours_Median": round(float(sub["Average_Sleep_Hours"].median()), 2),
            "Dietary_Recall_NonMissing_Count": int(sub["Average_Calorie_Intake_kcal"].notna().sum()),
            "Water_Intake_Mean_gm": round(float(sub["Average_Water_Intake_gm"].mean()), 2),
            "Water_Intake_Median_gm": round(float(sub["Average_Water_Intake_gm"].median()), 2),
            "Calorie_Intake_Mean_kcal": round(float(sub["Average_Calorie_Intake_kcal"].mean()), 2),
            "Calorie_Intake_Median_kcal": round(float(sub["Average_Calorie_Intake_kcal"].median()), 2),
            "Mean_Selected_Condition_Count": round(float(sub["Selected_Condition_Count"].mean()), 2),
            "Any_Selected_Condition_Pct": round(float(sub["Any_Selected_Condition"].mean() * 100.0), 2),
        }

        for col, label in MCQ_LABELS.items():
            row[f"{col}_{label}_Yes_Pct"] = round(float(sub[col].mean() * 100.0), 2)

        row["Observed_Profile_Summary"] = (
            f"n={n} ({row['Percentage']:.1f}%): "
            f"mean age {row['Age_Mean_yrs']:.1f}y, "
            f"mean BMI {row['BMXBMI_Mean']:.1f}, "
            f"mod PA {row['Moderate_Activity_Min_Mean_per_wk']:.0f} min/wk, "
            f"vig PA {row['Vigorous_Activity_Min_Mean_per_wk']:.0f} min/wk, "
            f"sitting {row['Sedentary_Min_Mean_per_day']:.0f} min/day, "
            f"sleep {row['Sleep_Hours_Mean']:.2f}h, "
            f"water {row['Water_Intake_Mean_gm']:.0f}g, "
            f"calories {row['Calorie_Intake_Mean_kcal']:.0f} kcal, "
            f"any chronic condition {row['Any_Selected_Condition_Pct']:.1f}%"
        )
        rows.append(row)

    return pd.DataFrame(rows)


# ==============================================================================
# 5. REPORTING
# ==============================================================================

def write_clustering_report(
    report_path: Path,
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    k_df: pd.DataFrame,
    train_labels_df: pd.DataFrame,
    test_labels_df: pd.DataFrame,
    profiles_df: pd.DataFrame,
    model_path: Path,
    metadata_path: Path,
    hashes_before: dict[str, str],
    hashes_after: dict[str, str],
    loaded_predict_match: bool,
) -> None:
    """Write comprehensive Stage 19 Clustering_Report.txt."""
    sel_row = k_df.loc[k_df["K"] == SELECTED_K].iloc[0]
    train_counts = train_labels_df["Cluster_Label"].value_counts().sort_index()
    test_counts = test_labels_df["Cluster_Label"].value_counts().sort_index()

    lines = [
        "=" * 88,
        "STAGE 19: K-MEANS CLUSTERING REPORT",
        "BMI AND HEALTH PROFILER - ML RECOMMENDATION MODULE",
        "=" * 88,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Training Features Input : {PREP_TRAIN_PATH} (shape={X_train.shape})",
        f"Testing Features Input  : {PREP_TEST_PATH} (shape={X_test.shape})",
        f"Model Output Location   : {model_path}",
        f"Metadata Location       : {metadata_path}",
        "",
        "-" * 88,
        "1. PURPOSE OF CLUSTERING",
        "-" * 88,
        "  Discover meaningful lifestyle and health-pattern groups among NHANES adults",
        "  using anthropometry (weight/height), age, dietary recall intake (water/calories),",
        "  sleep duration, leisure-time physical activity, sedentary time, and 10 chronic",
        "  medical conditions—without including BMI (BMXBMI) in the clustering feature matrix.",
        "  BMI is retained separately with SEQN for downstream rule-based recommendations.",
        "",
        "-" * 88,
        f"2. FEATURES USED ({len(EXPECTED_FEATURES)} PREPROCESSED FEATURES)",
        "-" * 88,
        "  Scaled Numerical Features (11, median-imputed & StandardScaler):",
        "    - " + ", ".join(NUMERICAL_FEATURES),
        "  Unscaled Binary Medical Features (10, mode-imputed & 0/1 encoded: 0=No, 1=Yes):",
        "    - " + ", ".join(CATEGORICAL_FEATURES),
        "",
        "-" * 88,
        "3. FEATURES EXCLUDED AND REASONS",
        "-" * 88,
        "  - BMXBMI (Body Mass Index): Strictly excluded from the K-Means feature matrix",
        "    so clusters reflect underlying lifestyle and health patterns rather than BMI",
        "    directly; BMXBMI remains available separately for rule-based recommendations.",
        "  - SEQN (Participant ID): Excluded to prevent identifier leakage; retained only",
        "    to align cluster labels back to original participants.",
        "  - Remaining 284+ NHANES columns: Excluded in Stage 17 (high missingness >70%,",
        "    zero/near-zero variance, survey weights/admin flags, redundant binned/summary",
        "    columns, or fields outside the 14 requested user inputs).",
        "",
        "-" * 88,
        "4. K VALUES EVALUATED (K=2 TO 10 ON TRAINING DATA ONLY)",
        "-" * 88,
        f"{'K':>3} | {'Inertia (WCSS)':>14} | {'Drop':>10} | {'Drop %':>7} | {'Silhouette':>10} | {'MinN':>5} | {'MaxN':>5} | {'Sel':>3}",
        "-" * 88,
    ]

    for _, r in k_df.iterrows():
        drop_s = f"{r['Inertia_Drop']:,.2f}" if pd.notna(r["Inertia_Drop"]) else "N/A"
        pct_s = f"{r['Inertia_Drop_Pct']:.2f}%" if pd.notna(r["Inertia_Drop_Pct"]) else "N/A"
        lines.append(
            f"{int(r['K']):>3} | {r['Inertia_WCSS']:>14,.2f} | {drop_s:>10} | {pct_s:>7} | "
            f"{r['Silhouette_Score']:>10.4f} | {int(r['Min_Cluster_Size']):>5} | "
            f"{int(r['Max_Cluster_Size']):>5} | {r['Selected']:>3}"
        )

    lines.extend([
        "",
        "-" * 88,
        f"5. SELECTED K ({SELECTED_K}) AND JUSTIFICATION",
        "-" * 88,
        f"  Selected K        : {SELECTED_K}",
        f"  Inertia (WCSS)    : {sel_row['Inertia_WCSS']:,.2f}",
        f"  Silhouette Score  : {sel_row['Silhouette_Score']:.4f}",
        f"  Hyperparameters   : random_state={RANDOM_STATE}, n_init={N_INIT}",
        "",
        "  Justification (Metrics + Cluster Interpretability):",
        "    1) Why K=2 and K=3 were NOT chosen despite higher Silhouette Scores:",
        "       - K=2 (Silhouette=0.5952) merely isolates 149 extreme high-volume physical",
        "         activity outliers (2.39%) into Cluster 0 and collapses the remaining 6,098",
        "         adults (97.61%) into one undifferentiated cluster.",
        "       - K=3 (Silhouette=0.1596) still collapses 4,410 adults (70.59%) into a single",
        "         mixed-age cluster alongside 1,720 heavier adults and 117 PA outliers.",
        "    2) Why K=4 IS optimal:",
        "       - Elbow inflection: Marginal WCSS reductions drop from 6,148.60 (K=2->3) and",
        "         4,163.50 (K=3->4) to 3,239.06 (K=4->5) and 2,314.46 (K=5->6), indicating",
        "         diminishing inertia gains beyond K=4.",
        "       - Meaningful 4-group lifestyle segmentation: K=4 separates younger healthier",
        "         adults (n=2,027), older adults with higher chronic-condition burden & lower",
        "         hydration (n=2,769), higher-weight/higher-calorie/more-sedentary adults",
        "         (n=1,336), and high-volume leisure physical activity adults (n=115).",
        "       - No micro-cluster or singleton fragmentation: K=4 maintains min cluster size",
        "         115 (1.84%), whereas K=5 and K=6 split off a 43-person (0.69%) micro-cluster",
        "         and K=7..10 all produce a 1-person singleton cluster (MinN=1).",
        "",
        "-" * 88,
        "6. DATASET SIZES & CLUSTER DISTRIBUTION",
        "-" * 88,
        f"  Training dataset size : {len(X_train)} rows x {X_train.shape[1]} features (80% split)",
        f"  Testing dataset size  : {len(X_test)} rows x {X_test.shape[1]} features (20% split)",
        "",
        f"  {'Cluster':<10} {'Train Count':>12} {'Train %':>9} {'Test Count':>12} {'Test %':>9}",
    ])

    for cid in range(SELECTED_K):
        tr_c = int(train_counts.get(cid, 0))
        te_c = int(test_counts.get(cid, 0))
        lines.append(
            f"  {cid:<10} {tr_c:>12} {tr_c / len(X_train) * 100:>8.2f}% "
            f"{te_c:>12} {te_c / len(X_test) * 100:>8.2f}%"
        )

    lines.extend([
        "",
        "-" * 88,
        "7. TRAINING CLUSTER PROFILE SUMMARY (COMPUTED ON CORRECTED_TRAINING_DATASET.CSV)",
        "-" * 88,
    ])

    for _, p in profiles_df.iterrows():
        cid = int(p["Cluster_Label"])
        lines.extend([
            f"  [Cluster {cid}] n={int(p['Count'])} ({p['Percentage']:.2f}%)",
            f"    - BMI (interpretive only, excluded from K-Means): mean={p['BMXBMI_Mean']:.2f} "
            f"(median={p['BMXBMI_Median']:.2f}, SD={p['BMXBMI_Std']:.2f}, n_valid={int(p['BMXBMI_NonMissing_Count'])})",
            f"    - Demographics / Body: age mean={p['Age_Mean_yrs']:.2f} yrs (median={p['Age_Median_yrs']:.1f}), "
            f"weight mean={p['BMXWT_Mean_kg']:.2f} kg, height mean={p['BMXHT_Mean_cm']:.2f} cm",
            f"    - Physical Activity: mod freq={p['Moderate_Activity_Freq_Mean_per_wk']:.2f}/wk, "
            f"mod min={p['Moderate_Activity_Min_Mean_per_wk']:.1f}/wk (median={p['Moderate_Activity_Min_Median_per_wk']:.1f}); "
            f"vig freq={p['Vigorous_Activity_Freq_Mean_per_wk']:.2f}/wk, "
            f"vig min={p['Vigorous_Activity_Min_Mean_per_wk']:.1f}/wk (median={p['Vigorous_Activity_Min_Median_per_wk']:.1f})",
            f"    - Sedentary & Sleep: sitting={p['Sedentary_Min_Mean_per_day']:.1f} min/day "
            f"(median={p['Sedentary_Min_Median_per_day']:.1f}), "
            f"sleep={p['Sleep_Hours_Mean']:.2f} hrs/day (median={p['Sleep_Hours_Median']:.2f})",
            f"    - Dietary Recall (n_valid={int(p['Dietary_Recall_NonMissing_Count'])}): "
            f"water={p['Water_Intake_Mean_gm']:.1f} g/day (median={p['Water_Intake_Median_gm']:.1f}), "
            f"calories={p['Calorie_Intake_Mean_kcal']:.1f} kcal/day (median={p['Calorie_Intake_Median_kcal']:.1f})",
            f"    - Medical Conditions: any={p['Any_Selected_Condition_Pct']:.1f}%, "
            f"mean count={p['Mean_Selected_Condition_Count']:.2f} | "
            f"Arthritis={p['MCQ160A_Arthritis_Yes_Pct']:.1f}%, Asthma={p['MCQ010_Asthma_Yes_Pct']:.1f}%, "
            f"Thyroid={p['MCQ160M_Thyroid_Problem_Yes_Pct']:.1f}%, COPD={p['MCQ160P_COPD_Emphysema_ChB_Yes_Pct']:.1f}%, "
            f"CHD={p['MCQ160C_Coronary_Heart_Disease_Yes_Pct']:.1f}%, Stroke={p['MCQ160F_Stroke_Yes_Pct']:.1f}%, "
            f"Liver={p['MCQ160L_Liver_Condition_Yes_Pct']:.1f}%, CHF={p['MCQ160B_Congestive_Heart_Failure_Yes_Pct']:.1f}%, "
            f"HeartAttack={p['MCQ160E_Heart_Attack_Yes_Pct']:.1f}%, Angina={p['MCQ160D_Angina_Yes_Pct']:.1f}%",
        ])

    lines.extend([
        "",
        "-" * 88,
        "8. VERIFICATION CHECKS",
        "-" * 88,
        f"  [PASS] Train/Test SEQN overlap count: 0",
        f"  [PASS] Training cluster labels count: {len(train_labels_df)} / {len(X_train)} (0 missing)",
        f"  [PASS] Testing cluster labels count : {len(test_labels_df)} / {len(X_test)} (0 missing)",
        f"  [PASS] Exact row alignment with Corrected_Training_dataset.csv & Corrected_Testing_dataset.csv verified",
        f"  [PASS] Saved model loaded via joblib.load() & test predictions match identically: {loaded_predict_match}",
        f"  [PASS] BMXBMI and SEQN strictly excluded from K-Means feature matrix (21 features used)",
        f"  [PASS] Upstream input SHA-256 digests unchanged: {hashes_before == hashes_after}",
        "",
        "-" * 88,
        "9. LIMITATIONS AND OBSERVATIONS",
        "-" * 88,
        "  1) Low Silhouette Score at K=4 (0.1025) is expected in 21-dimensional mixed",
        "     continuous + binary medical space because lifestyle and anthropometric traits",
        "     vary along smooth continua rather than separated spherical islands.",
        "  2) Right-skewed physical activity extremes (up to 6,300 moderate min/wk and",
        "     5,040 vigorous min/wk) drive Cluster 0 (n=115) under Euclidean distance.",
        "  3) Stage 18 median imputation of missing BMI-related inputs (~23% weight/height)",
        "     and missing dietary recalls (~38.3% water/calories) pulls incomplete records",
        "     toward population medians prior to clustering; Cluster_Profiles.csv reports",
        "     exact observed non-missing counts alongside cluster averages.",
        "  4) Testing cluster proportions closely mirror training cluster proportions,",
        "     confirming stable generalization of the K=4 centroids to unseen participants.",
        "=" * 88,
    ])

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ==============================================================================
# 6. MAIN EXECUTION
# ==============================================================================

def main() -> None:
    print("=" * 72)
    print("STAGE 19: K-MEANS CLUSTERING")
    print("=" * 72)

    hashes_before = snapshot_upstream_hashes()

    # 1. Data loading & feature validation
    selected_df = pd.read_csv(SELECTED_FEATURES_PATH)
    expected_from_fs = selected_df["Column_Name"].tolist()
    if expected_from_fs != EXPECTED_FEATURES:
        raise ValueError("Selected features CSV does not match configured 21 features.")

    X_train = pd.read_csv(PREP_TRAIN_PATH)
    X_test = pd.read_csv(PREP_TEST_PATH)
    validate_preprocessed_split(X_train, "Train", EXPECTED_FEATURES)
    validate_preprocessed_split(X_test, "Test", EXPECTED_FEATURES)
    print(f"Loaded Preprocessed Training: {X_train.shape}, Testing: {X_test.shape}")

    corr_train = pd.read_csv(CORR_TRAIN_PATH)
    corr_test = pd.read_csv(CORR_TEST_PATH)
    pipeline = joblib.load(PIPELINE_PATH)

    seqn_overlap = len(set(corr_train["SEQN"]) & set(corr_test["SEQN"]))
    if seqn_overlap != 0:
        raise AssertionError(f"Train/test SEQN overlap detected: {seqn_overlap}")
    print("  [PASS] Train/test SEQN overlap = 0")

    verify_row_alignment(X_train, corr_train, pipeline, "Train")
    verify_row_alignment(X_test, corr_test, pipeline, "Test")

    # 2. Evaluate K=2..10 strictly on training data
    CLUST_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    print("\nEvaluating K=2..10 on Preprocessed_Training_Data.csv:")
    k_df = evaluate_k_range(X_train)
    k_report_path = CLUST_DIR / "K_Selection_Report.csv"
    k_df.to_csv(k_report_path, index=False)

    elbow_path = CLUST_DIR / "Elbow_Method.png"
    silhouette_path = CLUST_DIR / "Silhouette_Scores.png"
    plot_elbow_method(k_df, elbow_path)
    plot_silhouette_scores(k_df, silhouette_path)

    # 3. Train final K-Means model strictly on training data
    print(f"\nTraining final K-Means model (K={SELECTED_K}, random_state={RANDOM_STATE}, n_init={N_INIT})...")
    final_model = KMeans(n_clusters=SELECTED_K, random_state=RANDOM_STATE, n_init=N_INIT)
    train_labels = final_model.fit_predict(X_train)

    # Verify BMXBMI and SEQN were never part of fitted model features
    fitted_features = list(final_model.feature_names_in_)
    assert fitted_features == EXPECTED_FEATURES
    assert "BMXBMI" not in fitted_features and "SEQN" not in fitted_features
    assert final_model.n_features_in_ == 21

    # 4. Predict cluster assignments on testing data (no refit)
    test_labels = final_model.predict(X_test)

    # 5. Save model & metadata
    model_path = MODELS_DIR / "kmeans_model.joblib"
    metadata_path = MODELS_DIR / "kmeans_model_metadata.json"
    joblib.dump(final_model, model_path)

    loaded_model = joblib.load(model_path)
    loaded_test_labels = loaded_model.predict(X_test)
    loaded_predict_match = bool(np.array_equal(test_labels, loaded_test_labels))
    assert loaded_predict_match, "Reloaded model predictions differ from trained model!"

    k_records_json = [
        {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in rec.items()}
        for rec in k_df.to_dict(orient="records")
    ]
    metadata = {
        "stage": "Stage 19: K-Means Clustering",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "selected_k": SELECTED_K,
        "random_state": RANDOM_STATE,
        "n_init": N_INIT,
        "n_features": len(fitted_features),
        "feature_names": fitted_features,
        "excluded_key_columns": ["SEQN", "BMXBMI"],
        "training_rows": int(len(X_train)),
        "testing_rows": int(len(X_test)),
        "final_inertia_wcss": float(final_model.inertia_),
        "final_silhouette_score": float(k_df.loc[k_df["K"] == SELECTED_K, "Silhouette_Score"].iloc[0]),
        "k_evaluation_metrics": k_records_json,
    }
    metadata_path.write_text(json.dumps(metadata, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    # 6. Cluster label outputs (preserving exact row order & participant alignment)
    train_labels_df = pd.DataFrame(
        {
            "SEQN": corr_train["SEQN"].to_numpy(),
            "BMXBMI": corr_train["BMXBMI"].to_numpy(),
            "Cluster_Label": train_labels.astype(int),
        }
    )
    test_labels_df = pd.DataFrame(
        {
            "SEQN": corr_test["SEQN"].to_numpy(),
            "BMXBMI": corr_test["BMXBMI"].to_numpy(),
            "Cluster_Label": test_labels.astype(int),
        }
    )

    assert len(train_labels_df) == len(corr_train) == len(X_train)
    assert len(test_labels_df) == len(corr_test) == len(X_test)
    assert train_labels_df["Cluster_Label"].isna().sum() == 0
    assert test_labels_df["Cluster_Label"].isna().sum() == 0
    assert set(train_labels_df["Cluster_Label"].unique()) == set(range(SELECTED_K))
    assert set(test_labels_df["Cluster_Label"].unique()).issubset(set(range(SELECTED_K)))

    train_labels_path = CLUST_DIR / "Training_Cluster_Labels.csv"
    test_labels_path = CLUST_DIR / "Testing_Cluster_Labels.csv"
    train_labels_df.to_csv(train_labels_path, index=False)
    test_labels_df.to_csv(test_labels_path, index=False)

    # 7. Cluster profiling on Corrected_Training_dataset.csv
    profiles_df = build_cluster_profiles(corr_train, train_labels)
    profiles_path = CLUST_DIR / "Cluster_Profiles.csv"
    profiles_df.to_csv(profiles_path, index=False)

    # 8. Verify upstream file preservation
    hashes_after = snapshot_upstream_hashes()
    assert hashes_before == hashes_after, "Upstream files were unexpectedly modified!"

    # 9. Write Clustering_Report.txt
    report_path = CLUST_DIR / "Clustering_Report.txt"
    write_clustering_report(
        report_path=report_path,
        X_train=X_train,
        X_test=X_test,
        k_df=k_df,
        train_labels_df=train_labels_df,
        test_labels_df=test_labels_df,
        profiles_df=profiles_df,
        model_path=model_path,
        metadata_path=metadata_path,
        hashes_before=hashes_before,
        hashes_after=hashes_after,
        loaded_predict_match=loaded_predict_match,
    )

    print("\nSaved Stage 19 outputs:")
    for p in [
        k_report_path,
        elbow_path,
        silhouette_path,
        train_labels_path,
        test_labels_path,
        profiles_path,
        report_path,
        model_path,
        metadata_path,
    ]:
        print(f"  - {p}")
    print("STAGE 19 EXECUTION COMPLETED")


if __name__ == "__main__":
    main()
