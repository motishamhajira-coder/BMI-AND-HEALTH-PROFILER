"""
Stage 14: Exploratory Data Analysis (EDA) on NHANES Training Dataset
===================================================================

Performs comprehensive, leakage-free Exploratory Data Analysis strictly on
`data/processed/Training_dataset.csv` (80% participant-level training split).
The testing dataset is NEVER loaded or inspected in this script.

Methodological safeguards:
- Uses ONLY `Training_dataset.csv`.
- Does not modify any existing raw, cleaned, integrated, or split files.
- Does not drop rows globally; handles missing values per analysis and reports
  exact sample counts (`n`).
- Identifies categorical, binary, numerical, survey-admin/weight, and identifier
  columns using `Feature_selection_report.csv` plus explicit domain rules.
- Audits NHANES special/residual codes (e.g., 7/9/99 non-response codes,
  5.397605346934028e-79 SAS zero-encoding artifacts, and sleep boundary codes 2/14)
  in-memory without altering saved datasets.

Outputs saved under `outputs/eda/`:
- distributions/
- correlations/
- relationships/
- EDA_summary.txt

Run from the `ml-recommendation` directory:
    python src/14_exploratory_data_analysis.py
"""

from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for reliable file export
import matplotlib.pyplot as plt
import seaborn as sns


# ==============================================================================
# 1. CONFIGURATION & DIRECTORY SETUP
# ==============================================================================

BASE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = BASE_DIR / "data" / "processed"
TRAIN_PATH = PROCESSED_DIR / "Training_dataset.csv"
FEATURE_REPORT_PATH = PROCESSED_DIR / "Feature_selection_report.csv"

EDA_DIR = BASE_DIR / "outputs" / "eda"
DIST_DIR = EDA_DIR / "distributions"
CORR_DIR = EDA_DIR / "correlations"
REL_DIR = EDA_DIR / "relationships"
SUMMARY_PATH = EDA_DIR / "EDA_summary.txt"

for directory in (EDA_DIR, DIST_DIR, CORR_DIR, REL_DIR):
    directory.mkdir(parents=True, exist_ok=True)

# Plot styling
sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 150,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
})

# Suppress benign seaborn/pandas future warnings during plotting
warnings.filterwarnings("ignore", category=FutureWarning)


# ==============================================================================
# 2. DATA LOADING & IN-MEMORY QUALITY AUDIT HELPERS
# ==============================================================================

# Residual NHANES Refused / Don't Know codes detected in dietary survey fields
# (These are mapped to NaN ONLY in an in-memory working copy for clean EDA.)
RESIDUAL_SPECIAL_CODES: dict[str, list[int]] = {
    "DBQ095Z": [99],
    "DBD100": [9],
    "DRQSPREP": [9],
    "DR1STY": [9],
    "DR1SKY": [99],
    "DRQSDIET": [9],
    "DR1_300": [9],
    "DR1TWSZ": [99],
    "DRD340": [7, 9],
    "DRD360": [7, 9],
    "DR2_300": [9],
    "DR2TWSZ": [99],
}

MEDICAL_CONDITION_LABELS: dict[str, str] = {
    "MCQ160A": "Arthritis",
    "AGQ030": "Hay Fever (past yr)",
    "MCQ010": "Asthma (ever)",
    "MCQ220": "Cancer / Malignancy",
    "MCQ160M": "Thyroid Problem",
    "MCQ560": "Gallbladder Surgery",
    "MCQ550": "Gallstones",
    "MCQ160P": "COPD / Emphysema / ChB",
    "MCQ160L": "Liver Condition",
    "MCQ053": "Anemia Treatment (3 mo)",
    "MCQ160C": "Coronary Heart Disease",
    "MCQ160F": "Stroke",
    "MCQ160B": "Congestive Heart Failure",
    "MCQ160E": "Heart Attack",
    "MCQ160D": "Angina",
    "OSQ230": "Metal Objects in Body",
}

CORE_NUMERICAL_LABELS: dict[str, str] = {
    "RIDAGEYR": "Age (years)",
    "BMXWT": "Weight (kg)",
    "BMXHT": "Height (cm)",
    "BMXBMI": "BMI (kg/m^2)",
    "DR1TKCAL": "Day 1 Energy (kcal)",
    "DR1TPROT": "Day 1 Protein (g)",
    "DR1TCARB": "Day 1 Carbs (g)",
    "DR1TSUGR": "Day 1 Sugars (g)",
    "DR1TFIBE": "Day 1 Fiber (g)",
    "DR1TTFAT": "Day 1 Total Fat (g)",
    "DR1TSFAT": "Day 1 Sat. Fat (g)",
    "DR1TSODI": "Day 1 Sodium (mg)",
    "DR1_320Z": "Day 1 Plain Water (g)",
    "DR1TALCO": "Day 1 Alcohol (g)",
    "Moderate_Activity_Minutes_Weekly": "Moderate PA (min/wk)",
    "Vigorous_Activity_Minutes_Weekly": "Vigorous PA (min/wk)",
    "PAD680": "Daily Sitting (min/day)",
    "SLD012": "Weekday Sleep (hrs)",
    "SLD013": "Weekend Sleep (hrs)",
    "Average_Sleep_Hours": "Avg Sleep (hrs/day)",
    "Reported_Ever_Condition_Count": "Chronic Condition Count",
}


def load_training_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load strictly the training dataset and feature selection metadata."""
    if not TRAIN_PATH.is_file():
        raise FileNotFoundError(f"Training dataset not found: {TRAIN_PATH}")
    if not FEATURE_REPORT_PATH.is_file():
        raise FileNotFoundError(
            f"Feature selection report not found: {FEATURE_REPORT_PATH}"
        )

    raw_train = pd.read_csv(TRAIN_PATH)
    feature_meta = pd.read_csv(FEATURE_REPORT_PATH)
    return raw_train, feature_meta


def audit_and_prepare_working_copy(
    raw_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict]:
    """
    Audit NHANES special encodings and SAS floating-point zero artifacts in the
    raw training dataframe, then create a clean in-memory working copy for EDA
    without modifying any file on disk.
    """
    df = raw_df.copy()

    # 1. Detect SAS IEEE/IBM-370 zero-underflow representation (~5.397605346934028e-79)
    #    In pandas.read_sas(), SAS numeric 0.0 in .xpt files can decode to ~5.3976e-79.
    sas_tiny_counts: dict[str, int] = {}
    num_cols = df.select_dtypes(include=[np.number]).columns
    for col in num_cols:
        s = df[col]
        tiny_mask = s.notna() & (s > 0) & (s.abs() < 1e-70)
        cnt = int(tiny_mask.sum())
        if cnt > 0:
            sas_tiny_counts[col] = cnt
            df.loc[tiny_mask, col] = 0.0

    # 2. Detect residual NHANES Refused (7) / Don't Know (9 / 99) codes in categorical fields
    residual_code_counts: dict[str, dict[int, int]] = {}
    for col, codes in RESIDUAL_SPECIAL_CODES.items():
        if col in df.columns:
            found = {}
            for code in codes:
                cnt = int((df[col] == code).sum())
                if cnt > 0:
                    found[code] = cnt
            if found:
                residual_code_counts[col] = found
                df[col] = df[col].replace(codes, np.nan)

    # 3. Check sleep boundary-censored records (2 = <3h, 14 = >=14h)
    censored_sleep_count = 0
    if "Sleep_Estimate_Contains_Censored_Value" in df.columns:
        censored_sleep_count = int(
            (df["Sleep_Estimate_Contains_Censored_Value"] == True).sum()
        )

    # 4. Derive helper categorical columns in-memory for stratified visualizations
    helper_cols: dict[str, pd.Series] = {}
    if "BMXBMI" in df.columns:
        helper_cols["BMI_Category"] = pd.cut(
            df["BMXBMI"],
            bins=[0, 18.5, 25.0, 30.0, 35.0, 40.0, np.inf],
            labels=[
                "Underweight (<18.5)",
                "Normal (18.5-24.9)",
                "Overweight (25.0-29.9)",
                "Obesity I (30.0-34.9)",
                "Obesity II (35.0-39.9)",
                "Obesity III (>=40.0)",
            ],
            right=False,
        )

    if "RIDAGEYR" in df.columns:
        helper_cols["Age_Group"] = pd.cut(
            df["RIDAGEYR"],
            bins=[20, 30, 40, 50, 60, 70, 85],
            labels=["20-29", "30-39", "40-49", "50-59", "60-69", "70-80"],
            right=False,
        )

    if "RIAGENDR" in df.columns:
        helper_cols["Gender_Label"] = df["RIAGENDR"].map({1.0: "Male", 2.0: "Female"})

    if helper_cols:
        df = pd.concat([df, pd.DataFrame(helper_cols, index=df.index)], axis=1)

    audit_info = {
        "sas_tiny_cols_count": len(sas_tiny_counts),
        "sas_tiny_sample": dict(list(sas_tiny_counts.items())[:15]),
        "sas_tiny_all": sas_tiny_counts,
        "residual_code_counts": residual_code_counts,
        "censored_sleep_count": censored_sleep_count,
    }
    return df, audit_info


def classify_columns(
    df: pd.DataFrame, feature_meta: pd.DataFrame
) -> dict[str, list[str]]:
    """
    Partition columns by analytical role using Feature_selection_report.csv,
    ensuring identifiers, survey admin/weights, and constant/high-missing columns
    are separated from numerical and categorical analysis variables.
    """
    meta_map = feature_meta.set_index("Column_Name").to_dict(orient="index")
    groups: dict[str, list[str]] = {
        "identifier": [],
        "survey_weight_or_admin": [],
        "numerical_core": [],
        "categorical_or_binary": [],
        "time_string": [],
        "boolean_quality_flag": [],
        "high_missing_gt70": [],
        "constant_zero_var": [],
    }

    for col in df.columns:
        if col in {"BMI_Category", "Age_Group", "Gender_Label"}:
            continue
        info = meta_map.get(col, {})
        kind = info.get("Feature_Kind", "")
        miss_pct = float(df[col].isna().mean() * 100.0)
        nuniq = int(df[col].nunique(dropna=True))

        if col == "SEQN" or kind == "Identifier":
            groups["identifier"].append(col)
        elif kind in {"Survey Weight (Numeric)", "Survey Metadata / Admin"}:
            groups["survey_weight_or_admin"].append(col)
        elif nuniq <= 1:
            groups["constant_zero_var"].append(col)
        elif miss_pct > 70.0:
            groups["high_missing_gt70"].append(col)
        elif kind == "Time String (HH:MM)":
            groups["time_string"].append(col)
        elif kind == "Boolean Flag":
            groups["boolean_quality_flag"].append(col)
        elif col == "DRD370Q" or kind in {"Categorical", "Binary / Categorical"}:
            # DRD370Q is a 1/2 binary flag (Swordfish eaten); DRD370QQ is its count
            groups["categorical_or_binary"].append(col)
        elif kind == "Numerical" and pd.api.types.is_numeric_dtype(df[col]):
            groups["numerical_core"].append(col)
        else:
            groups["categorical_or_binary"].append(col)

    return groups


def save_fig(fig: plt.Figure, out_path: Path) -> None:
    """Save figure cleanly with tight layout and close memory buffer."""
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


# ==============================================================================
# 3. SECTION A: BMI ANALYSIS
# ==============================================================================

def analyze_bmi(df: pd.DataFrame) -> dict:
    """Analyze BMI distribution, boxplot outliers, and WHO categories."""
    bmi = df["BMXBMI"].dropna()
    n_valid = len(bmi)
    n_miss = int(df["BMXBMI"].isna().sum())

    q1, median, q3 = bmi.quantile([0.25, 0.50, 0.75])
    iqr = q3 - q1
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr
    low_outliers = int((bmi < lower_fence).sum())
    high_outliers = int((bmi > upper_fence).sum())

    # Plot 1: Histogram + KDE and Boxplot
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    sns.histplot(bmi, bins=45, kde=True, color="#2b6cb0", alpha=0.65, ax=axes[0])
    axes[0].axvline(bmi.mean(), color="#c53030", linestyle="--", linewidth=1.6,
                    label=f"Mean: {bmi.mean():.2f}")
    axes[0].axvline(median, color="#2f855a", linestyle="-", linewidth=1.6,
                    label=f"Median: {median:.2f}")
    for cutoff, lbl in [(18.5, "18.5"), (25.0, "25"), (30.0, "30")]:
        axes[0].axvline(cutoff, color="#4a5568", linestyle=":", linewidth=1.1)
        axes[0].text(cutoff + 0.3, axes[0].get_ylim()[1] * 0.92, lbl,
                     fontsize=8, color="#2d3748")
    axes[0].set_title(f"BMI Distribution (Histogram & KDE)\n(n={n_valid:,}, missing={n_miss:,})")
    axes[0].set_xlabel("Body Mass Index (kg/m²)")
    axes[0].set_ylabel("Participant Count")
    axes[0].legend()

    sns.boxplot(x=bmi, color="#63b3ed", fliersize=3.5, ax=axes[1])
    axes[1].axvline(upper_fence, color="#c53030", linestyle="--", linewidth=1.4,
                    label=f"Upper IQR Fence: {upper_fence:.2f}")
    axes[1].set_title(
        f"BMI Boxplot & Outlier Detection (IQR Method)\n"
        f"(High outliers > {upper_fence:.1f}: {high_outliers:,}; Low < {lower_fence:.1f}: {low_outliers:,})"
    )
    axes[1].set_xlabel("Body Mass Index (kg/m²)")
    axes[1].legend(loc="lower right")

    save_fig(fig, DIST_DIR / "01_bmi_distribution.png")

    # Plot 2: WHO BMI Category Distribution
    cat_counts = df["BMI_Category"].value_counts().reindex(df["BMI_Category"].cat.categories)
    cat_pcts = (cat_counts / n_valid * 100.0).round(2)

    fig, ax = plt.subplots(figsize=(10, 5.2))
    palette = ["#63b3ed", "#48bb78", "#ecc94b", "#ed8936", "#e53e3e", "#9b2c2c"]
    bars = ax.bar(range(len(cat_counts)), cat_counts.values, color=palette, edgecolor="#2d3748")
    ax.set_xticks(range(len(cat_counts)))
    ax.set_xticklabels(cat_counts.index, rotation=20, ha="right")
    ax.set_ylabel("Participant Count")
    ax.set_title(
        f"WHO BMI Category Distribution in Training Set\n"
        f"(Valid n={n_valid:,}; Missing BMXBMI={n_miss:,})"
    )
    for bar, cnt, pct in zip(bars, cat_counts.values, cat_pcts.values):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + max(cat_counts.values) * 0.015,
            f"{cnt:,}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )
    ax.set_ylim(0, max(cat_counts.values) * 1.18)
    save_fig(fig, DIST_DIR / "02_bmi_categories.png")

    return {
        "n_valid": n_valid,
        "n_missing": n_miss,
        "mean": float(bmi.mean()),
        "std": float(bmi.std()),
        "median": float(median),
        "q1": float(q1),
        "q3": float(q3),
        "iqr": float(iqr),
        "min": float(bmi.min()),
        "max": float(bmi.max()),
        "skew": float(bmi.skew()),
        "lower_fence": float(lower_fence),
        "upper_fence": float(upper_fence),
        "low_outliers": low_outliers,
        "high_outliers": high_outliers,
        "category_counts": cat_counts.to_dict(),
        "category_pcts": cat_pcts.to_dict(),
    }


# ==============================================================================
# 4. SECTION B: DEMOGRAPHIC ANALYSIS
# ==============================================================================

def analyze_demographics(df: pd.DataFrame) -> dict:
    """Analyze age, gender, age across genders, and BMI across age & gender."""
    age = df["RIDAGEYR"].dropna()
    gender_counts = df["Gender_Label"].value_counts()

    # Plot 3 (distributions): Age, Gender, Age by Gender
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))

    sns.histplot(age, bins=30, kde=True, color="#3182ce", alpha=0.65, ax=axes[0])
    axes[0].axvline(age.mean(), color="#c53030", linestyle="--", label=f"Mean: {age.mean():.1f}")
    axes[0].axvline(age.median(), color="#2f855a", linestyle="-", label=f"Median: {age.median():.1f}")
    axes[0].set_title(f"Adult Age Distribution (RIDAGEYR)\n(n={len(age):,}, top-coded at 80)")
    axes[0].set_xlabel("Age (years)")
    axes[0].set_ylabel("Participant Count")
    axes[0].legend()

    bars = axes[1].bar(
        gender_counts.index,
        gender_counts.values,
        color=["#ed64a6", "#4299e1"],
        edgecolor="#2d3748",
    )
    axes[1].set_title(f"Gender Distribution (RIAGENDR)\n(n={len(df):,}, missing=0)")
    axes[1].set_ylabel("Participant Count")
    for bar, cnt in zip(bars, gender_counts.values):
        pct = cnt / len(df) * 100.0
        axes[1].text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + len(df) * 0.015,
            f"{cnt:,}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=9,
        )
    axes[1].set_ylim(0, max(gender_counts.values) * 1.18)

    sns.kdeplot(
        data=df, x="RIDAGEYR", hue="Gender_Label", fill=True, common_norm=False,
        palette={"Male": "#4299e1", "Female": "#ed64a6"}, alpha=0.4, ax=axes[2]
    )
    axes[2].set_title(f"Age Distribution Across Genders\n(n={len(df):,})")
    axes[2].set_xlabel("Age (years)")
    axes[2].set_ylabel("Density")

    save_fig(fig, DIST_DIR / "03_demographic_distributions.png")

    # Plot 1 (relationships): BMI across Age Groups and Genders
    bmi_demo = df.dropna(subset=["BMXBMI", "Age_Group", "Gender_Label"])
    fig, axes = plt.subplots(1, 2, figsize=(15, 5.5))

    sns.boxplot(
        data=bmi_demo,
        x="Age_Group",
        y="BMXBMI",
        hue="Gender_Label",
        palette={"Male": "#4299e1", "Female": "#ed64a6"},
        fliersize=2.5,
        ax=axes[0],
    )
    axes[0].set_title(f"BMI Distribution Across Age Groups & Genders\n(n={len(bmi_demo):,})")
    axes[0].set_xlabel("Age Group (years)")
    axes[0].set_ylabel("BMI (kg/m²)")
    axes[0].legend(title="Gender")

    sns.pointplot(
        data=bmi_demo,
        x="Age_Group",
        y="BMXBMI",
        hue="Gender_Label",
        palette={"Male": "#2b6cb0", "Female": "#b83280"},
        errorbar=("ci", 95),
        dodge=0.2,
        ax=axes[1],
    )
    axes[1].set_title(f"Mean BMI (95% CI) by Age Group & Gender\n(n={len(bmi_demo):,})")
    axes[1].set_xlabel("Age Group (years)")
    axes[1].set_ylabel("Mean BMI (kg/m²)")
    axes[1].legend(title="Gender")

    save_fig(fig, REL_DIR / "01_bmi_by_age_and_gender.png")

    age_by_gender = df.groupby("Gender_Label")["RIDAGEYR"].agg(["count", "mean", "std", "median"])
    bmi_by_gender = bmi_demo.groupby("Gender_Label")["BMXBMI"].agg(["count", "mean", "std", "median"])
    bmi_by_age_grp = bmi_demo.groupby("Age_Group", observed=False)["BMXBMI"].agg(["count", "mean", "median"])

    return {
        "age_stats": age.describe().to_dict(),
        "age_topcoded_80_count": int((age == 80).sum()),
        "gender_counts": gender_counts.to_dict(),
        "age_by_gender": age_by_gender.to_dict(orient="index"),
        "bmi_by_gender": bmi_by_gender.to_dict(orient="index"),
        "bmi_by_age_group": bmi_by_age_grp.to_dict(orient="index"),
    }


# ==============================================================================
# 5. SECTION C: DIETARY ANALYSIS
# ==============================================================================

def analyze_dietary(df: pd.DataFrame) -> dict:
    """Analyze calorie, macronutrient, micronutrient, water, and dietary behavior variables."""
    macro_cols = [
        ("DR1TKCAL", "Energy Intake (kcal/day)", "#dd6b20"),
        ("DR1TPROT", "Protein Intake (g/day)", "#3182ce"),
        ("DR1TCARB", "Carbohydrate Intake (g/day)", "#38a169"),
        ("DR1TTFAT", "Total Fat Intake (g/day)", "#d69e2e"),
        ("DR1TSUGR", "Total Sugars (g/day)", "#e53e3e"),
        ("DR1TFIBE", "Dietary Fiber (g/day)", "#319795"),
    ]

    # Plot 4: Calorie & Macronutrients Day 1
    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    macro_stats = {}
    for ax, (col, label, color) in zip(axes.flat, macro_cols):
        s = df[col].dropna()
        macro_stats[col] = {
            "n": int(len(s)),
            "missing": int(df[col].isna().sum()),
            "mean": float(s.mean()),
            "std": float(s.std()),
            "median": float(s.median()),
            "p95": float(s.quantile(0.95)),
            "p99": float(s.quantile(0.99)),
            "min": float(s.min()),
            "max": float(s.max()),
            "zero_count": int((s == 0).sum()),
        }
        sns.histplot(s, bins=45, kde=True, color=color, alpha=0.6, ax=ax)
        ax.axvline(s.median(), color="#1a202c", linestyle="-", linewidth=1.4,
                   label=f"Median: {s.median():.1f}")
        ax.axvline(s.quantile(0.95), color="#c53030", linestyle="--", linewidth=1.2,
                   label=f"95th pct: {s.quantile(0.95):.1f}")
        ax.set_title(f"{label}\n(n={len(s):,}, max={s.max():.0f})")
        ax.set_xlabel(label)
        ax.set_ylabel("Count")
        ax.legend(fontsize=8)

    save_fig(fig, DIST_DIR / "04_dietary_calorie_and_macros_day1.png")

    # Plot 5: Sodium, Water, Day1 vs Day2 Energy, and Dietary Behaviors
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    # Sodium
    sod = df["DR1TSODI"].dropna()
    sns.histplot(sod, bins=45, kde=True, color="#805ad5", alpha=0.6, ax=axes[0, 0])
    axes[0, 0].axvline(2300, color="#c53030", linestyle="--", linewidth=1.5,
                       label="2,300 mg guideline")
    axes[0, 0].axvline(sod.median(), color="#1a202c", linestyle="-", linewidth=1.4,
                       label=f"Median: {sod.median():.0f} mg")
    axes[0, 0].set_title(f"Day 1 Sodium Intake (DR1TSODI)\n(n={len(sod):,})")
    axes[0, 0].set_xlabel("Sodium (mg/day)")
    axes[0, 0].set_ylabel("Count")
    axes[0, 0].legend()

    # Plain water
    wat = df["DR1_320Z"].dropna()
    sns.histplot(wat[wat <= wat.quantile(0.99)], bins=40, kde=True,
                 color="#00b5d8", alpha=0.6, ax=axes[0, 1])
    axes[0, 1].axvline(wat.median(), color="#1a202c", linestyle="-", linewidth=1.4,
                       label=f"Median: {wat.median():.0f} g")
    axes[0, 1].set_title(
        f"Day 1 Plain Water Intake (DR1_320Z, <=99th pct)\n"
        f"(n={len(wat):,}, full max={wat.max():.0f} g)"
    )
    axes[0, 1].set_xlabel("Plain Water (grams/day)")
    axes[0, 1].set_ylabel("Count")
    axes[0, 1].legend()

    # Day 1 vs Day 2 Energy Comparison
    d1_kcal = df["DR1TKCAL"].dropna()
    d2_kcal = df["DR2TKCAL"].dropna()
    sns.kdeplot(d1_kcal, label=f"Day 1 (n={len(d1_kcal):,}, med={d1_kcal.median():.0f})",
                color="#dd6b20", linewidth=2, ax=axes[1, 0])
    sns.kdeplot(d2_kcal, label=f"Day 2 (n={len(d2_kcal):,}, med={d2_kcal.median():.0f})",
                color="#2b6cb0", linewidth=2, linestyle="--", ax=axes[1, 0])
    axes[1, 0].set_title("Day 1 vs Day 2 Calorie Intake Comparison")
    axes[1, 0].set_xlabel("Energy Intake (kcal/day)")
    axes[1, 0].set_ylabel("Density")
    axes[1, 0].legend()

    # Dietary behaviors (Yes=1 vs No=2 rates)
    behav_cols = [
        ("DRQSDIET", "On Special Diet"),
        ("DR1STY", "Salt Added at Table"),
        ("DBQ930", "Main Meal Planner"),
        ("DBQ940", "Main Food Shopper"),
        ("DRD340", "Ate Shellfish (30d)"),
        ("DRD360", "Ate Fish (30d)"),
    ]
    behav_rows = []
    for col, lbl in behav_cols:
        valid = df[col].dropna()
        valid = valid[valid.isin([1.0, 2.0])]
        yes_pct = (valid == 1.0).mean() * 100.0
        behav_rows.append({"Label": f"{lbl}\n(n={len(valid):,})", "Yes %": yes_pct, "No %": 100.0 - yes_pct})
    behav_df = pd.DataFrame(behav_rows)
    y_pos = np.arange(len(behav_df))
    axes[1, 1].barh(y_pos, behav_df["Yes %"], color="#3182ce", label="Yes (1)")
    axes[1, 1].barh(y_pos, behav_df["No %"], left=behav_df["Yes %"], color="#cbd5e0", label="No (2)")
    axes[1, 1].set_yticks(y_pos)
    axes[1, 1].set_yticklabels(behav_df["Label"])
    axes[1, 1].set_xlabel("Percentage of Valid Responses (%)")
    axes[1, 1].set_title("Key Dietary Behavior Indicators (Valid Responses)")
    axes[1, 1].legend(loc="lower right")
    for idx, yp in enumerate(behav_df["Yes %"]):
        axes[1, 1].text(min(yp + 1.5, 92), idx, f"{yp:.1f}%", va="center", fontsize=8.5)

    save_fig(fig, DIST_DIR / "05_dietary_micronutrients_water_day1_vs_day2.png")

    # Additional nutrient summary stats for report
    extra_cols = ["DR1TSFAT", "DR1TCHOL", "DR1TSODI", "DR1TPOTA", "DR1_320Z", "DR1TALCO", "DR2TKCAL"]
    for col in extra_cols:
        s = df[col].dropna()
        macro_stats[col] = {
            "n": int(len(s)),
            "missing": int(df[col].isna().sum()),
            "mean": float(s.mean()),
            "std": float(s.std()),
            "median": float(s.median()),
            "p95": float(s.quantile(0.95)),
            "p99": float(s.quantile(0.99)),
            "min": float(s.min()),
            "max": float(s.max()),
            "zero_count": int((s == 0).sum()),
        }

    # Unusual extreme values check
    extreme_dietary = {
        "DR1TKCAL_lt_500": int((df["DR1TKCAL"] < 500).sum()),
        "DR1TKCAL_gt_5000": int((df["DR1TKCAL"] > 5000).sum()),
        "DR1_320Z_gt_8000g": int((df["DR1_320Z"] > 8000).sum()),
        "DR1TSODI_gt_6000mg": int((df["DR1TSODI"] > 6000).sum()),
        "DR1TALCO_gt_0": int((df["DR1TALCO"] > 0).sum()),
    }

    return {"nutrient_stats": macro_stats, "extreme_counts": extreme_dietary}


# ==============================================================================
# 6. SECTION D: PHYSICAL ACTIVITY ANALYSIS
# ==============================================================================

def analyze_physical_activity(df: pd.DataFrame) -> dict:
    """Analyze physical activity, sedentary behavior, and relationship with BMI."""
    mod_min = df["Moderate_Activity_Minutes_Weekly"].dropna()
    vig_min = df["Vigorous_Activity_Minutes_Weekly"].dropna()
    tot_min = df["Total_Activity_Minutes_Weekly"].dropna()
    sed_min = df["PAD680"].dropna()
    sed_order = ["Low", "Moderate", "High"]
    sed_counts = df["Sedentary_Category"].value_counts().reindex(sed_order)

    # Plot 6: Physical activity & sedentary distributions
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))

    sns.histplot(mod_min[mod_min <= mod_min.quantile(0.98)], bins=35, kde=True,
                 color="#38a169", alpha=0.65, ax=axes[0, 0])
    axes[0, 0].axvline(mod_min.median(), color="#1a202c", linestyle="-",
                       label=f"Median: {mod_min.median():.0f} min/wk")
    axes[0, 0].axvline(150, color="#c53030", linestyle="--",
                       label="WHO 150 min/wk target")
    axes[0, 0].set_title(
        f"Moderate Leisure Activity (<=98th pct)\n"
        f"(n={len(mod_min):,}, missing={df['Moderate_Activity_Minutes_Weekly'].isna().sum():,}, max={mod_min.max():.0f})"
    )
    axes[0, 0].set_xlabel("Moderate Activity (minutes/week)")
    axes[0, 0].set_ylabel("Count")
    axes[0, 0].legend()

    sns.histplot(vig_min[vig_min <= vig_min.quantile(0.98)], bins=35, kde=True,
                 color="#dd6b20", alpha=0.65, ax=axes[0, 1])
    axes[0, 1].axvline(vig_min.median(), color="#1a202c", linestyle="-",
                       label=f"Median: {vig_min.median():.0f} min/wk")
    axes[0, 1].axvline(75, color="#c53030", linestyle="--",
                       label="WHO 75 min/wk vigorous target")
    axes[0, 1].set_title(
        f"Vigorous Leisure Activity (<=98th pct)\n"
        f"(n={len(vig_min):,}, missing={df['Vigorous_Activity_Minutes_Weekly'].isna().sum():,}, max={vig_min.max():.0f})"
    )
    axes[0, 1].set_xlabel("Vigorous Activity (minutes/week)")
    axes[0, 1].set_ylabel("Count")
    axes[0, 1].legend()

    sns.histplot(sed_min, bins=30, kde=True, color="#805ad5", alpha=0.65, ax=axes[1, 0])
    axes[1, 0].axvline(sed_min.median(), color="#1a202c", linestyle="-",
                       label=f"Median: {sed_min.median():.0f} min/day")
    axes[1, 0].axvline(240, color="#2f855a", linestyle=":", label="240 min (Low/Mod)")
    axes[1, 0].axvline(480, color="#c53030", linestyle=":", label="480 min (Mod/High)")
    axes[1, 0].set_title(f"Daily Sedentary Sitting Time (PAD680)\n(n={len(sed_min):,}, missing={df['PAD680'].isna().sum():,})")
    axes[1, 0].set_xlabel("Sitting Minutes per Day")
    axes[1, 0].set_ylabel("Count")
    axes[1, 0].legend(fontsize=8)

    bars = axes[1, 1].bar(sed_counts.index, sed_counts.values,
                          color=["#48bb78", "#ecc94b", "#e53e3e"], edgecolor="#2d3748")
    axes[1, 1].set_title(
        f"Sedentary Category Distribution\n"
        f"(n={int(sed_counts.sum()):,}; Low <240m, Mod 240-480m, High >480m)"
    )
    axes[1, 1].set_ylabel("Participant Count")
    for bar, cnt in zip(bars, sed_counts.values):
        pct = cnt / sed_counts.sum() * 100.0
        axes[1, 1].text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + sed_counts.max() * 0.015,
            f"{cnt:,}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=9,
        )
    axes[1, 1].set_ylim(0, sed_counts.max() * 1.18)

    save_fig(fig, DIST_DIR / "06_physical_activity_and_sedentary.png")

    # Plot 2 (relationships): BMI vs Physical Activity & Sedentary Behavior
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.2))

    bmi_sed = df.dropna(subset=["BMXBMI", "Sedentary_Category"])
    sns.boxplot(
        data=bmi_sed, x="Sedentary_Category", y="BMXBMI", order=sed_order,
        palette=["#48bb78", "#ecc94b", "#e53e3e"], fliersize=2.5, ax=axes[0]
    )
    axes[0].set_title(f"BMI vs Sedentary Category\n(n={len(bmi_sed):,})")
    axes[0].set_xlabel("Sedentary Category")
    axes[0].set_ylabel("BMI (kg/m²)")

    bmi_mod = df.dropna(subset=["BMXBMI", "Moderate_Activity_Minutes_Weekly"]).copy()
    bmi_mod["Mod_PA_Quartile"] = pd.qcut(
        bmi_mod["Moderate_Activity_Minutes_Weekly"], q=4,
        labels=["Q1 (Lowest)", "Q2", "Q3", "Q4 (Highest)"]
    )
    sns.boxplot(
        data=bmi_mod, x="Mod_PA_Quartile", y="BMXBMI",
        palette="Greens", fliersize=2.5, ax=axes[1]
    )
    axes[1].set_title(f"BMI vs Moderate Activity Quartiles\n(n={len(bmi_mod):,})")
    axes[1].set_xlabel("Moderate Weekly PA Quartile")
    axes[1].set_ylabel("BMI (kg/m²)")

    bmi_vig = df.dropna(subset=["BMXBMI", "Vigorous_Activity_Minutes_Weekly"]).copy()
    bmi_vig["Vig_PA_Quartile"] = pd.qcut(
        bmi_vig["Vigorous_Activity_Minutes_Weekly"], q=4,
        labels=["Q1 (Lowest)", "Q2", "Q3", "Q4 (Highest)"]
    )
    sns.boxplot(
        data=bmi_vig, x="Vig_PA_Quartile", y="BMXBMI",
        palette="Oranges", fliersize=2.5, ax=axes[2]
    )
    axes[2].set_title(f"BMI vs Vigorous Activity Quartiles\n(n={len(bmi_vig):,})")
    axes[2].set_xlabel("Vigorous Weekly PA Quartile")
    axes[2].set_ylabel("BMI (kg/m²)")

    save_fig(fig, REL_DIR / "02_bmi_vs_physical_activity.png")

    return {
        "moderate_min_stats": mod_min.describe().to_dict(),
        "vigorous_min_stats": vig_min.describe().to_dict(),
        "total_min_stats": tot_min.describe().to_dict(),
        "pad680_stats": sed_min.describe().to_dict(),
        "sedentary_counts": sed_counts.to_dict(),
        "bmi_by_sedentary": bmi_sed.groupby("Sedentary_Category")["BMXBMI"].agg(["count", "mean", "median"]).reindex(sed_order).to_dict(orient="index"),
        "bmi_by_mod_quartile": bmi_mod.groupby("Mod_PA_Quartile", observed=False)["BMXBMI"].agg(["count", "mean", "median"]).to_dict(orient="index"),
        "bmi_by_vig_quartile": bmi_vig.groupby("Vig_PA_Quartile", observed=False)["BMXBMI"].agg(["count", "mean", "median"]).to_dict(orient="index"),
    }


# ==============================================================================
# 7. SECTION E: SLEEP ANALYSIS
# ==============================================================================

def analyze_sleep(df: pd.DataFrame) -> dict:
    """Analyze sleep duration, categories, censored boundary codes, and BMI relationship."""
    avg_sleep = df["Average_Sleep_Hours"].dropna()
    sleep_order = ["Short Sleep", "7-9 Hours", "Long Sleep"]
    sleep_counts = df["Sleep_Category"].value_counts().reindex(sleep_order)

    # Plot 7: Sleep distributions
    fig, axes = plt.subplots(1, 3, figsize=(16, 5))

    sns.histplot(avg_sleep, bins=25, kde=True, color="#4c51bf", alpha=0.65, ax=axes[0])
    axes[0].axvline(7, color="#2f855a", linestyle="--", label="7h (Recommended Min)")
    axes[0].axvline(9, color="#c53030", linestyle="--", label="9h (Recommended Max)")
    axes[0].set_title(
        f"Average Daily Sleep Hours\n(n={len(avg_sleep):,}, mean={avg_sleep.mean():.2f}h, med={avg_sleep.median():.2f}h)"
    )
    axes[0].set_xlabel("Weighted Average Sleep (hours/day)")
    axes[0].set_ylabel("Count")
    axes[0].legend(fontsize=8)

    sleep_melted = df[["SLD012", "SLD013"]].rename(
        columns={"SLD012": "Weekday (SLD012)", "SLD013": "Weekend (SLD013)"}
    ).melt(var_name="Day Type", value_name="Sleep Hours").dropna()
    sns.boxplot(data=sleep_melted, x="Day Type", y="Sleep Hours",
                palette=["#667eea", "#9f7aea"], fliersize=3, ax=axes[1])
    axes[1].set_title(
        f"Weekday vs Weekend Sleep Duration\n"
        f"(Weekday n={df['SLD012'].notna().sum():,}, Weekend n={df['SLD013'].notna().sum():,})"
    )
    axes[1].set_ylabel("Sleep Duration (hours)")

    bars = axes[2].bar(sleep_counts.index, sleep_counts.values,
                       color=["#ed8936", "#48bb78", "#4299e1"], edgecolor="#2d3748")
    axes[2].set_title(f"Sleep Duration Category Distribution\n(n={int(sleep_counts.sum()):,})")
    axes[2].set_ylabel("Participant Count")
    for bar, cnt in zip(bars, sleep_counts.values):
        pct = cnt / sleep_counts.sum() * 100.0
        axes[2].text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + sleep_counts.max() * 0.015,
            f"{cnt:,}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=9,
        )
    axes[2].set_ylim(0, sleep_counts.max() * 1.18)

    save_fig(fig, DIST_DIR / "07_sleep_analysis.png")

    # Plot 3 (relationships): BMI vs Sleep
    bmi_sleep = df.dropna(subset=["BMXBMI", "Sleep_Category"]).copy()
    bmi_sleep["Sleep_Bin"] = pd.cut(
        bmi_sleep["Average_Sleep_Hours"],
        bins=[0, 5.5, 6.5, 7.5, 8.5, 9.5, 15],
        labels=["<=5.5h", "5.5-6.5h", "6.5-7.5h", "7.5-8.5h", "8.5-9.5h", ">9.5h"],
    )

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))
    sns.boxplot(
        data=bmi_sleep, x="Sleep_Category", y="BMXBMI", order=sleep_order,
        palette=["#ed8936", "#48bb78", "#4299e1"], fliersize=2.5, ax=axes[0]
    )
    axes[0].set_title(f"BMI Across Sleep Categories\n(n={len(bmi_sleep):,})")
    axes[0].set_xlabel("Sleep Category")
    axes[0].set_ylabel("BMI (kg/m²)")

    sns.pointplot(
        data=bmi_sleep, x="Sleep_Bin", y="BMXBMI", color="#4c51bf",
        errorbar=("ci", 95), ax=axes[1]
    )
    axes[1].set_title(f"Mean BMI (95% CI) Across Sleep Duration Bins\n(n={len(bmi_sleep):,})")
    axes[1].set_xlabel("Average Daily Sleep Bin")
    axes[1].set_ylabel("Mean BMI (kg/m²)")

    save_fig(fig, REL_DIR / "03_bmi_vs_sleep.png")

    return {
        "avg_sleep_stats": avg_sleep.describe().to_dict(),
        "weekday_sleep_stats": df["SLD012"].dropna().describe().to_dict(),
        "weekend_sleep_stats": df["SLD013"].dropna().describe().to_dict(),
        "sleep_category_counts": sleep_counts.to_dict(),
        "bmi_by_sleep_category": bmi_sleep.groupby("Sleep_Category")["BMXBMI"].agg(["count", "mean", "median"]).reindex(sleep_order).to_dict(orient="index"),
    }


# ==============================================================================
# 8. SECTION F: MEDICAL CONDITION ANALYSIS
# ==============================================================================

def analyze_medical(df: pd.DataFrame) -> dict:
    """Analyze medical condition prevalence and chronic condition burden."""
    prev_rows = []
    for col, label in MEDICAL_CONDITION_LABELS.items():
        if col not in df.columns:
            continue
        valid = df[col].dropna()
        valid = valid[valid.isin([1.0, 2.0])]
        yes_cnt = int((valid == 1.0).sum())
        n_val = int(len(valid))
        pct = (yes_cnt / n_val * 100.0) if n_val > 0 else 0.0
        prev_rows.append({
            "col": col,
            "label": label,
            "yes_count": yes_cnt,
            "valid_n": n_val,
            "prevalence_pct": pct,
        })

    prev_df = pd.DataFrame(prev_rows).sort_values("prevalence_pct", ascending=True)

    cond_cnt = df["Reported_Ever_Condition_Count"].dropna()
    cnt_dist = cond_cnt.value_counts().sort_index()

    # Plot 8: Medical condition prevalence & condition count distribution
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.5))

    bars = axes[0].barh(
        prev_df["label"], prev_df["prevalence_pct"],
        color="#3182ce", edgecolor="#2d3748", alpha=0.85
    )
    axes[0].set_title(f"Prevalence of Reported Medical Conditions\n(Training Set n={len(df):,}, valid responses per item)")
    axes[0].set_xlabel("Prevalence (% Yes)")
    for bar, (_, row) in zip(bars, prev_df.iterrows()):
        axes[0].text(
            bar.get_width() + 0.5,
            bar.get_y() + bar.get_height() / 2.0,
            f"{row['prevalence_pct']:.1f}% ({row['yes_count']:,}/{row['valid_n']:,})",
            va="center",
            fontsize=8,
        )
    axes[0].set_xlim(0, prev_df["prevalence_pct"].max() * 1.32)

    bars2 = axes[1].bar(
        cnt_dist.index.astype(int).astype(str), cnt_dist.values,
        color="#e53e3e", alpha=0.8, edgecolor="#2d3748"
    )
    axes[1].set_title(
        f"Chronic Condition Burden (Reported_Ever_Condition_Count)\n"
        f"(n={len(cond_cnt):,}, missing={df['Reported_Ever_Condition_Count'].isna().sum():,})"
    )
    axes[1].set_xlabel("Number of Ever-Diagnosed Conditions (0-8)")
    axes[1].set_ylabel("Participant Count")
    for bar, cnt in zip(bars2, cnt_dist.values):
        pct = cnt / len(cond_cnt) * 100.0
        axes[1].text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + cnt_dist.max() * 0.015,
            f"{cnt:,}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    axes[1].set_ylim(0, cnt_dist.max() * 1.18)

    save_fig(fig, DIST_DIR / "08_medical_conditions.png")

    return {
        "prevalence_table": prev_df.sort_values("prevalence_pct", ascending=False).to_dict(orient="records"),
        "condition_count_dist": {int(k): int(v) for k, v in cnt_dist.items()},
    }


# ==============================================================================
# 9. SECTION G: MISSING VALUE ANALYSIS
# ==============================================================================

def analyze_missingness(raw_df: pd.DataFrame, work_df: pd.DataFrame, feature_meta: pd.DataFrame) -> dict:
    """Analyze missing-value counts and percentages across all 309 columns (no imputation)."""
    total_rows = len(raw_df)
    orig_cols = [c for c in raw_df.columns]
    miss_df = pd.DataFrame({
        "Column": orig_cols,
        "Raw_Missing_Count": [int(raw_df[c].isna().sum()) for c in orig_cols],
        "Raw_Missing_Pct": [float(raw_df[c].isna().mean() * 100.0) for c in orig_cols],
        "Clean_EDA_Missing_Count": [int(work_df[c].isna().sum()) for c in orig_cols],
        "Clean_EDA_Missing_Pct": [float(work_df[c].isna().mean() * 100.0) for c in orig_cols],
    })

    cat_map = feature_meta.set_index("Column_Name")["Category"].to_dict()
    miss_df["Category"] = miss_df["Column"].map(cat_map).fillna("Other")

    # Select key representative + highest-missingness columns for visualization
    key_cols_to_show = [
        "RIDAGEYR", "RIAGENDR", "Reported_Ever_Condition_Count", "MCQ010", "MCQ160A",
        "PAD680", "Sedentary_Category", "SLD012", "Average_Sleep_Hours", "Sleep_Category",
        "Moderate_Activity_Minutes_Weekly", "BMXHT", "BMXWT", "BMXBMI", "OSQ230",
        "DR1TKCAL", "DR1TSODI", "DRQSDIET", "DR2TKCAL",
        "DBD100", "DBQ301", "Vigorous_Activity_Minutes_Weekly", "Total_Activity_Minutes_Weekly",
        "DRD350A", "MCQ195", "MCQ035", "MCQ230A", "DR1SKY", "MCQ170L", "DRQSDT1"
    ]
    sub = miss_df[miss_df["Column"].isin(key_cols_to_show)].sort_values("Raw_Missing_Pct", ascending=True)

    domain_summary = (
        miss_df.groupby("Category")
        .agg(
            Total_Cols=("Column", "count"),
            Zero_Missing_Cols=("Raw_Missing_Pct", lambda s: int((s == 0).sum())),
            Gt70_Missing_Cols=("Raw_Missing_Pct", lambda s: int((s > 70).sum())),
            Mean_Missing_Pct=("Raw_Missing_Pct", "mean"),
            Median_Missing_Pct=("Raw_Missing_Pct", "median"),
            Max_Missing_Pct=("Raw_Missing_Pct", "max"),
        )
        .sort_values("Mean_Missing_Pct", ascending=True)
    )

    # Plot 9: Missingness overview
    fig, axes = plt.subplots(1, 2, figsize=(16, 8.5))

    colors = [
        "#c53030" if pct > 70 else "#dd6b20" if pct > 35 else "#ecc94b" if pct > 10 else "#48bb78"
        for pct in sub["Raw_Missing_Pct"]
    ]
    bars = axes[0].barh(sub["Column"], sub["Raw_Missing_Pct"], color=colors, edgecolor="#2d3748")
    axes[0].axvline(70, color="#c53030", linestyle="--", linewidth=1.3, label="70% High-Missingness Threshold")
    axes[0].set_title(f"Missingness Across Representative Features\n(Training Set n={total_rows:,}; Raw Missing %)")
    axes[0].set_xlabel("Missing Percentage (%)")
    axes[0].legend(loc="lower right")
    for bar, pct in zip(bars, sub["Raw_Missing_Pct"]):
        axes[0].text(pct + 0.8, bar.get_y() + bar.get_height() / 2.0, f"{pct:.1f}%", va="center", fontsize=7.5)
    axes[0].set_xlim(0, 108)

    y_pos = np.arange(len(domain_summary))
    axes[1].barh(y_pos - 0.18, domain_summary["Mean_Missing_Pct"], height=0.35,
                 color="#3182ce", label="Mean Missing % across all cols")
    axes[1].barh(y_pos + 0.18, domain_summary["Max_Missing_Pct"], height=0.35,
                 color="#a0aec0", label="Max Missing % in domain")
    axes[1].set_yticks(y_pos)
    axes[1].set_yticklabels(domain_summary.index)
    axes[1].set_xlabel("Missing Percentage (%)")
    axes[1].set_title("Domain-Level Missingness Summary (All 309 Columns)")
    axes[1].legend(loc="lower right")
    axes[1].set_xlim(0, 110)

    save_fig(fig, DIST_DIR / "09_missing_values_overview.png")

    tiers = {
        "zero_missing_cols": int((miss_df["Raw_Missing_Pct"] == 0).sum()),
        "low_missing_lt10pct": int(((miss_df["Raw_Missing_Pct"] > 0) & (miss_df["Raw_Missing_Pct"] < 10)).sum()),
        "moderate_missing_10_to_35pct": int(((miss_df["Raw_Missing_Pct"] >= 10) & (miss_df["Raw_Missing_Pct"] <= 35)).sum()),
        "recall_missing_35_to_70pct": int(((miss_df["Raw_Missing_Pct"] > 35) & (miss_df["Raw_Missing_Pct"] <= 70)).sum()),
        "excessive_missing_gt70pct": int((miss_df["Raw_Missing_Pct"] > 70).sum()),
    }

    return {
        "tiers": tiers,
        "domain_summary": domain_summary.to_dict(orient="index"),
        "miss_table": miss_df,
    }


# ==============================================================================
# 10. SECTION H: CORRELATION ANALYSIS
# ==============================================================================

def analyze_correlations(df: pd.DataFrame, col_groups: dict[str, list[str]]) -> dict:
    """
    Compute correlations strictly among appropriate continuous/ordinal numerical
    variables (excluding SEQN, survey weights/admin codes, categorical codes,
    constant columns, and >70% missing columns).
    """
    selected_cols = [c for c in CORE_NUMERICAL_LABELS if c in df.columns]
    corr_df = df[selected_cols]
    pearson_mat = corr_df.corr(method="pearson")

    # Plot 1 (correlations): Core Numerical Correlation Heatmap
    pretty_labels = [CORE_NUMERICAL_LABELS[c] for c in selected_cols]
    plot_mat = pearson_mat.copy()
    plot_mat.index = pretty_labels
    plot_mat.columns = pretty_labels

    mask = np.triu(np.ones_like(plot_mat, dtype=bool), k=1)
    fig, ax = plt.subplots(figsize=(15, 12.5))
    sns.heatmap(
        plot_mat,
        mask=mask,
        annot=True,
        fmt=".2f",
        cmap="RdBu_r",
        center=0.0,
        vmin=-1.0,
        vmax=1.0,
        square=True,
        linewidths=0.4,
        annot_kws={"size": 7.5},
        cbar_kws={"shrink": 0.8, "label": "Pearson r"},
        ax=ax,
    )
    ax.set_title(
        f"Pearson Correlation Matrix of Core Numerical Variables\n"
        f"(Training Set n={len(df):,}, pairwise complete obs; IDs/categoricals/admin excluded)"
    )
    plt.xticks(rotation=40, ha="right")
    plt.yticks(rotation=0)
    save_fig(fig, CORR_DIR / "01_core_numerical_correlation_heatmap.png")

    # Compute correlations with BMXBMI across ALL suitable numerical ML features
    # (excluding deterministic BMI components BMXWT/BMXHT, SEQN, admin/weights, and >70% missing)
    excluded_from_bmi_rank = {"BMXBMI", "BMXWT", "BMXHT", "SEQN", "WTDRD1", "WTDR2D"}
    candidate_num_cols = [
        c for c in col_groups["numerical_core"]
        if c not in excluded_from_bmi_rank and df[c].nunique(dropna=True) > 1
    ]

    bmi_corrs = []
    for col in candidate_num_cols:
        pair = df[["BMXBMI", col]].dropna()
        if len(pair) < 50 or pair[col].std() == 0:
            continue
        r_pearson = float(pair["BMXBMI"].corr(pair[col], method="pearson"))
        r_spearman = float(pair["BMXBMI"].corr(pair[col], method="spearman"))
        bmi_corrs.append({
            "column": col,
            "n_pair": int(len(pair)),
            "pearson_r": r_pearson,
            "spearman_rho": r_spearman,
            "abs_pearson": abs(r_pearson),
        })

    bmi_corr_df = pd.DataFrame(bmi_corrs).sort_values("abs_pearson", ascending=False)
    top_pos = bmi_corr_df[bmi_corr_df["pearson_r"] > 0].head(10)
    top_neg = bmi_corr_df[bmi_corr_df["pearson_r"] < 0].head(10)
    top_combined = pd.concat([top_neg, top_pos]).sort_values("pearson_r", ascending=True)

    # Plot 2 (correlations): Top positive & negative correlations with BMI
    fig, ax = plt.subplots(figsize=(11, 7))
    bar_colors = ["#e53e3e" if r > 0 else "#3182ce" for r in top_combined["pearson_r"]]
    bars = ax.barh(
        [f"{r['column']} (n={r['n_pair']:,})" for _, r in top_combined.iterrows()],
        top_combined["pearson_r"],
        color=bar_colors,
        edgecolor="#2d3748",
    )
    ax.axvline(0, color="#1a202c", linewidth=1.0)
    ax.set_title(
        "Top Positive & Negative Correlations with BMI (BMXBMI)\n"
        "(Excludes BMXWT, BMXHT, SEQN, categorical codes, and >70% missing features)"
    )
    ax.set_xlabel("Pearson Correlation Coefficient (r)")
    for bar, r_val in zip(bars, top_combined["pearson_r"]):
        offset = 0.004 if r_val >= 0 else -0.004
        ha = "left" if r_val >= 0 else "right"
        ax.text(r_val + offset, bar.get_y() + bar.get_height() / 2.0,
                f"{r_val:+.3f}", va="center", ha=ha, fontsize=8.5)
    max_abs = max(abs(top_combined["pearson_r"].min()), abs(top_combined["pearson_r"].max()))
    ax.set_xlim(-max_abs * 1.25, max_abs * 1.25)
    save_fig(fig, CORR_DIR / "02_top_bmi_correlations.png")

    # Strongest pairwise correlations across core features (excluding deterministic/same-domain pairs? Keep all, report clearly)
    strong_pairs = []
    for i, c1 in enumerate(selected_cols):
        for j in range(i + 1, len(selected_cols)):
            c2 = selected_cols[j]
            r_val = float(pearson_mat.loc[c1, c2])
            if abs(r_val) >= 0.25:
                strong_pairs.append((c1, c2, r_val))
    strong_pairs.sort(key=lambda x: abs(x[2]), reverse=True)

    return {
        "core_corr_cols_count": len(selected_cols),
        "bmi_top_positive": top_pos.to_dict(orient="records"),
        "bmi_top_negative": top_neg.to_dict(orient="records"),
        "strong_core_pairs": strong_pairs[:25],
    }


# ==============================================================================
# 11. SECTION I: BMI AND LIFESTYLE RELATIONSHIPS
# ==============================================================================

def analyze_bmi_lifestyle_relationships(df: pd.DataFrame) -> dict:
    """Examine BMI vs dietary intake, special diet, and medical indicators."""
    # Plot 4 (relationships): BMI vs Dietary Intake & Special Diet
    fig, axes = plt.subplots(2, 3, figsize=(16, 9.5))

    diet_pairs = [
        ("DR1TKCAL", "Day 1 Energy (kcal)", "#dd6b20"),
        ("DR1TPROT", "Day 1 Protein (g)", "#3182ce"),
        ("DR1TCARB", "Day 1 Carbohydrates (g)", "#38a169"),
        ("DR1TTFAT", "Day 1 Total Fat (g)", "#d69e2e"),
        ("DR1TFIBE", "Day 1 Dietary Fiber (g)", "#319795"),
    ]

    diet_rel_stats = {}
    for ax, (col, label, color) in zip(axes.flat[:5], diet_pairs):
        sub = df[["BMXBMI", col]].dropna()
        # Trim top 1% extreme dietary tail visually while reporting full-sample r
        r_p = float(sub["BMXBMI"].corr(sub[col], method="pearson"))
        r_s = float(sub["BMXBMI"].corr(sub[col], method="spearman"))
        diet_rel_stats[col] = {"n": int(len(sub)), "pearson_r": r_p, "spearman_rho": r_s}

        vis = sub[sub[col] <= sub[col].quantile(0.99)]
        sns.regplot(
            data=vis, x=col, y="BMXBMI",
            scatter_kws={"alpha": 0.18, "s": 10, "color": color},
            line_kws={"color": "#1a202c", "linewidth": 1.8},
            ax=ax,
        )
        ax.set_title(
            f"BMI vs {label}\n(n={len(sub):,}, Pearson r={r_p:+.3f}, Spearman={r_s:+.3f})"
        )
        ax.set_xlabel(label)
        ax.set_ylabel("BMI (kg/m²)")

    # 6th panel: BMI vs On Special Diet (DRQSDIET: 1=Yes, 2=No)
    sdiet = df[["BMXBMI", "DRQSDIET"]].dropna()
    sdiet = sdiet[sdiet["DRQSDIET"].isin([1.0, 2.0])].copy()
    sdiet["Special_Diet"] = sdiet["DRQSDIET"].map({1.0: "Yes (On Special Diet)", 2.0: "No"})
    sns.boxplot(
        data=sdiet, x="Special_Diet", y="BMXBMI",
        palette=["#e53e3e", "#4299e1"], fliersize=2.5, ax=axes[1, 2]
    )
    axes[1, 2].set_title(f"BMI by Special Diet Status (DRQSDIET)\n(n={len(sdiet):,})")
    axes[1, 2].set_xlabel("Special Diet Status")
    axes[1, 2].set_ylabel("BMI (kg/m²)")
    sdiet_summary = sdiet.groupby("Special_Diet")["BMXBMI"].agg(["count", "mean", "median"]).to_dict(orient="index")

    save_fig(fig, REL_DIR / "04_bmi_vs_dietary_intake.png")

    # Plot 5 (relationships): BMI vs Medical Indicators
    med_bmi = df.dropna(subset=["BMXBMI", "Reported_Ever_Condition_Count"]).copy()
    med_bmi["Cond_Group"] = med_bmi["Reported_Ever_Condition_Count"].apply(
        lambda x: "4+" if x >= 4 else str(int(x))
    )
    cond_order = ["0", "1", "2", "3", "4+"]

    fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.8))
    sns.boxplot(
        data=med_bmi, x="Cond_Group", y="BMXBMI", order=cond_order,
        palette="Reds", fliersize=2.5, ax=axes[0]
    )
    axes[0].set_title(f"BMI vs Chronic Medical Condition Count\n(n={len(med_bmi):,})")
    axes[0].set_xlabel("Number of Ever-Diagnosed Conditions")
    axes[0].set_ylabel("BMI (kg/m²)")

    key_med_cols = [
        "MCQ160A", "MCQ550", "MCQ560", "MCQ160B", "MCQ160C",
        "MCQ160E", "MCQ160M", "MCQ160L", "MCQ160P", "MCQ010", "MCQ220"
    ]
    med_diffs = []
    for col in key_med_cols:
        sub = df[["BMXBMI", col]].dropna()
        sub = sub[sub[col].isin([1.0, 2.0])]
        yes_bmi = sub.loc[sub[col] == 1.0, "BMXBMI"]
        no_bmi = sub.loc[sub[col] == 2.0, "BMXBMI"]
        if len(yes_bmi) >= 10 and len(no_bmi) >= 10:
            med_diffs.append({
                "col": col,
                "label": MEDICAL_CONDITION_LABELS.get(col, col),
                "yes_n": int(len(yes_bmi)),
                "yes_mean": float(yes_bmi.mean()),
                "no_mean": float(no_bmi.mean()),
                "diff": float(yes_bmi.mean() - no_bmi.mean()),
            })
    med_diff_df = pd.DataFrame(med_diffs).sort_values("diff", ascending=True)
    y_pos = np.arange(len(med_diff_df))
    colors = ["#e53e3e" if d > 0 else "#3182ce" for d in med_diff_df["diff"]]
    bars = axes[1].barh(y_pos, med_diff_df["diff"], color=colors, edgecolor="#2d3748")
    axes[1].axvline(0, color="#1a202c", linewidth=1.0)
    axes[1].set_yticks(y_pos)
    axes[1].set_yticklabels([f"{r['label']} (Yes n={r['yes_n']:,})" for _, r in med_diff_df.iterrows()])
    axes[1].set_xlabel("Mean BMI Difference (Yes minus No, kg/m²)")
    axes[1].set_title("Mean BMI Difference by Medical Condition Status")
    for bar, d in zip(bars, med_diff_df["diff"]):
        offset = 0.08 if d >= 0 else -0.08
        ha = "left" if d >= 0 else "right"
        axes[1].text(d + offset, bar.get_y() + bar.get_height() / 2.0, f"{d:+.2f}", va="center", ha=ha, fontsize=8.5)
    max_d = max(abs(med_diff_df["diff"].min()), abs(med_diff_df["diff"].max()))
    axes[1].set_xlim(-max_d * 1.3, max_d * 1.3)

    save_fig(fig, REL_DIR / "05_bmi_vs_medical_indicators.png")

    return {
        "diet_bmi_corrs": diet_rel_stats,
        "special_diet_bmi": sdiet_summary,
        "bmi_by_condition_group": med_bmi.groupby("Cond_Group")["BMXBMI"].agg(["count", "mean", "median"]).reindex(cond_order).to_dict(orient="index"),
        "medical_bmi_diffs": med_diff_df.sort_values("diff", ascending=False).to_dict(orient="records"),
    }


# ==============================================================================
# 12. SUMMARY REPORT GENERATION (EDA_summary.txt)
# ==============================================================================

def write_eda_summary(
    raw_df: pd.DataFrame,
    work_df: pd.DataFrame,
    feature_meta: pd.DataFrame,
    col_groups: dict[str, list[str]],
    audit_info: dict,
    bmi_res: dict,
    demo_res: dict,
    diet_res: dict,
    pa_res: dict,
    sleep_res: dict,
    med_res: dict,
    miss_res: dict,
    corr_res: dict,
    rel_res: dict,
) -> None:
    """Write comprehensive EDA_summary.txt covering all 9 required sections."""
    lines: list[str] = []

    def add(line: str = "") -> None:
        lines.append(line)

    add("=" * 88)
    add("EXPLORATORY DATA ANALYSIS (EDA) SUMMARY REPORT")
    add("NHANES BMI AND HEALTH PROFILER - ML RECOMMENDATION MODULE")
    add("=" * 88)
    add(f"Source Dataset Analyzed : {TRAIN_PATH.name} (80% training split ONLY)")
    add("Testing Dataset Usage   : EXCLUDED (0 rows accessed; zero data leakage)")
    add("")

    # 1. Dataset Dimensions
    add("-" * 88)
    add("1. DATASET DIMENSIONS & VARIABLE CLASSIFICATION")
    add("-" * 88)
    add(f"Training Dataset Shape  : {raw_df.shape[0]:,} rows x {raw_df.shape[1]} columns")
    add(f"Unique Participants     : {raw_df['SEQN'].nunique():,} (duplicate SEQN = {int(raw_df['SEQN'].duplicated().sum())})")
    add("Column Role Breakdown (from Feature_selection_report.csv + training split audit):")
    for role, cols in col_groups.items():
        add(f"  - {role:<24}: {len(cols):>3} columns")
    add("")

    # 2. Column Descriptions (grouped cleanly by domain)
    add("-" * 88)
    add("2. COLUMN DESCRIPTIONS (BY DOMAIN CATEGORY)")
    add("-" * 88)
    for cat, sub in feature_meta.groupby("Category", sort=True):
        add(f"\n[{cat}] ({len(sub)} columns)")
        max_rows = 30 if len(sub) <= 30 else 25
        for _, row in sub.head(max_rows).iterrows():
            add(f"  - {row['Column_Name']:<36} | {row['Feature_Kind']:<23} | {row['Description']}")
        if len(sub) > max_rows:
            add(f"  ... ({len(sub) - max_rows} additional columns in {cat}; Day 1 & Day 2 nutrients, fatty-acid subcomponents, shellfish & fish indicators)")
    add("")

    # 3. Descriptive Statistics
    add("-" * 88)
    add("3. DESCRIPTIVE STATISTICS (KEY VARIABLES - TRAINING SET)")
    add("-" * 88)
    key_desc_cols = [
        "RIDAGEYR", "BMXWT", "BMXHT", "BMXBMI",
        "DR1TKCAL", "DR1TPROT", "DR1TCARB", "DR1TSUGR", "DR1TFIBE", "DR1TTFAT",
        "DR1TSFAT", "DR1TSODI", "DR1_320Z", "DR1TALCO", "DR2TKCAL",
        "Moderate_Activity_Minutes_Weekly", "Vigorous_Activity_Minutes_Weekly",
        "Total_Activity_Minutes_Weekly", "PAD680",
        "SLD012", "SLD013", "Average_Sleep_Hours", "Reported_Ever_Condition_Count"
    ]
    desc = work_df[key_desc_cols].describe().T
    add(f"{'Feature':<34} {'Count':>7} {'Mean':>10} {'Std':>10} {'Min':>9} {'50%':>10} {'Max':>10}")
    for col, r in desc.iterrows():
        add(
            f"{col:<34} {int(r['count']):>7,} {r['mean']:>10.2f} {r['std']:>10.2f} "
            f"{r['min']:>9.2f} {r['50%']:>10.2f} {r['max']:>10.2f}"
        )
    add("")

    # 4. Missing-Value Analysis
    add("-" * 88)
    add("4. MISSING-VALUE ANALYSIS (NO IMPUTATION PERFORMED)")
    add("-" * 88)
    tiers = miss_res["tiers"]
    add(f"Total Columns: {raw_df.shape[1]}")
    add(f"  - 0.00% Missing           : {tiers['zero_missing_cols']} columns")
    add(f"  - >0% to <10% Missing     : {tiers['low_missing_lt10pct']} columns (Sleep, core Medical, PAD680, DBQ930-945)")
    add(f"  - 10% to 35% Missing      : {tiers['moderate_missing_10_to_35pct']} columns (BMX anthropometry ~23.4%, Moderate PA ~22.2%, OSQ230 26.8%)")
    add(f"  - >35% to 70% Missing     : {tiers['recall_missing_35_to_70pct']} columns (DR1 ~38.3%, DR2 ~44.9%, Vigorous/Total PA ~55.9-57.1%, DBQ301/330 ~55.0%)")
    add(f"  - >70% Missing (Skip/Rare): {tiers['excessive_missing_gt70pct']} columns (Dietary sub-questions DRD350*Q/DRD370*Q, DRQSDT*, follow-up MCQ*)")
    add("\nDomain-Level Missingness Summary (Raw Training Set):")
    add(f"{'Domain Category':<40} {'Cols':>5} {'0%-Miss':>8} {'>70%-Miss':>10} {'Mean%':>8} {'Max%':>8}")
    for cat, st in miss_res["domain_summary"].items():
        add(
            f"{cat:<40} {int(st['Total_Cols']):>5} {int(st['Zero_Missing_Cols']):>8} "
            f"{int(st['Gt70_Missing_Cols']):>10} {st['Mean_Missing_Pct']:>7.2f}% {st['Max_Missing_Pct']:>7.2f}%"
        )
    add("")

    # 5. Important Distribution Observations
    add("-" * 88)
    add("5. IMPORTANT DISTRIBUTION OBSERVATIONS")
    add("-" * 88)
    add("A. BMI (BMXBMI):")
    add(f"  - Valid n = {bmi_res['n_valid']:,} (missing = {bmi_res['n_missing']:,}, {bmi_res['n_missing']/len(raw_df)*100:.2f}%).")
    add(f"  - Mean = {bmi_res['mean']:.2f} kg/m^2, SD = {bmi_res['std']:.2f}, Median = {bmi_res['median']:.2f}, IQR = {bmi_res['iqr']:.2f} (Q1={bmi_res['q1']:.2f}, Q3={bmi_res['q3']:.2f}).")
    add(f"  - Right-skewed distribution (skewness = {bmi_res['skew']:.2f}, min = {bmi_res['min']:.1f}, max = {bmi_res['max']:.1f}).")
    add(f"  - IQR outlier fences: [{bmi_res['lower_fence']:.2f}, {bmi_res['upper_fence']:.2f}] -> {bmi_res['high_outliers']} high outliers (> {bmi_res['upper_fence']:.2f}), {bmi_res['low_outliers']} low outliers.")
    add("  - WHO Categories (among valid BMI):")
    for cat, cnt in bmi_res["category_counts"].items():
        add(f"      * {cat:<24}: {cnt:>5,} ({bmi_res['category_pcts'][cat]:.2f}%)")

    add("\nB. Demographics (RIDAGEYR, RIAGENDR):")
    add(f"  - Age range: 20 to 80 years (mean = {demo_res['age_stats']['mean']:.2f}, median = {demo_res['age_stats']['50%']:.1f}).")
    add(f"  - {demo_res['age_topcoded_80_count']:,} participants ({demo_res['age_topcoded_80_count']/len(raw_df)*100:.2f}%) are top-coded at age 80 per NHANES privacy policy.")
    add(f"  - Gender: Female = {demo_res['gender_counts'].get('Female', 0):,} ({demo_res['gender_counts'].get('Female', 0)/len(raw_df)*100:.2f}%), Male = {demo_res['gender_counts'].get('Male', 0):,} ({demo_res['gender_counts'].get('Male', 0)/len(raw_df)*100:.2f}%).")

    add("\nC. Dietary Intake & Behaviors:")
    add(f"  - Day 1 recall available for n = {diet_res['nutrient_stats']['DR1TKCAL']['n']:,} ({diet_res['nutrient_stats']['DR1TKCAL']['n']/len(raw_df)*100:.2f}%); Day 2 recall for n = {diet_res['nutrient_stats']['DR2TKCAL']['n']:,}.")
    add(f"  - Day 1 Energy (DR1TKCAL): median = {diet_res['nutrient_stats']['DR1TKCAL']['median']:.1f} kcal, mean = {diet_res['nutrient_stats']['DR1TKCAL']['mean']:.1f}, 95th pct = {diet_res['nutrient_stats']['DR1TKCAL']['p95']:.1f}, max = {diet_res['nutrient_stats']['DR1TKCAL']['max']:.1f}.")
    add(f"  - Nutrient distributions are strongly right-skewed (e.g., Sodium median = {diet_res['nutrient_stats']['DR1TSODI']['median']:.0f} mg, max = {diet_res['nutrient_stats']['DR1TSODI']['max']:.0f} mg; Water median = {diet_res['nutrient_stats']['DR1_320Z']['median']:.0f} g, max = {diet_res['nutrient_stats']['DR1_320Z']['max']:.0f} g).")
    add(f"  - Extreme dietary observations: kcal < 500 = {diet_res['extreme_counts']['DR1TKCAL_lt_500']}, kcal > 5,000 = {diet_res['extreme_counts']['DR1TKCAL_gt_5000']}, water > 8,000 g = {diet_res['extreme_counts']['DR1_320Z_gt_8000g']}, sodium > 6,000 mg = {diet_res['extreme_counts']['DR1TSODI_gt_6000mg']}.")

    add("\nD. Physical Activity & Sedentary Behavior:")
    add(f"  - Moderate PA (n={int(pa_res['moderate_min_stats']['count']):,}): median = {pa_res['moderate_min_stats']['50%']:.1f} min/wk, 75th pct = {pa_res['moderate_min_stats']['75%']:.1f}, max = {pa_res['moderate_min_stats']['max']:.1f}.")
    add(f"  - Vigorous PA (n={int(pa_res['vigorous_min_stats']['count']):,}): median = {pa_res['vigorous_min_stats']['50%']:.1f} min/wk, 75th pct = {pa_res['vigorous_min_stats']['75%']:.1f}, max = {pa_res['vigorous_min_stats']['max']:.1f}.")
    add(f"  - Daily Sitting (PAD680, n={int(pa_res['pad680_stats']['count']):,}): median = {pa_res['pad680_stats']['50%']:.0f} min/day (5.0 hrs), mean = {pa_res['pad680_stats']['mean']:.1f} min/day.")
    add("  - Sedentary Categories:")
    for cat, cnt in pa_res["sedentary_counts"].items():
        add(f"      * {cat:<10}: {int(cnt):>5,} ({cnt/sum(pa_res['sedentary_counts'].values())*100:.2f}%)")

    add("\nE. Sleep Duration:")
    add(f"  - Average Sleep Hours (n={int(sleep_res['avg_sleep_stats']['count']):,}): mean = {sleep_res['avg_sleep_stats']['mean']:.2f} h, median = {sleep_res['avg_sleep_stats']['50%']:.2f} h.")
    add(f"  - Weekend sleep (median {sleep_res['weekend_sleep_stats']['50%']:.1f} h, mean {sleep_res['weekend_sleep_stats']['mean']:.2f} h) is slightly longer than weekday sleep (median {sleep_res['weekday_sleep_stats']['50%']:.1f} h, mean {sleep_res['weekday_sleep_stats']['mean']:.2f} h).")
    add(f"  - {audit_info['censored_sleep_count']} training records contain boundary-censored sleep codes (2 = <3h or 14 = >=14h).")
    for cat, cnt in sleep_res["sleep_category_counts"].items():
        add(f"      * {cat:<12}: {int(cnt):>5,} ({cnt/sum(sleep_res['sleep_category_counts'].values())*100:.2f}%)")

    add("\nF. Medical Conditions:")
    add("  - Most prevalent ever-diagnosed/reported conditions:")
    for row in med_res["prevalence_table"][:8]:
        add(f"      * {row['label']:<25} ({row['col']}): {row['prevalence_pct']:.2f}% ({row['yes_count']:,}/{row['valid_n']:,})")
    add(f"  - Reported_Ever_Condition_Count: 0 conditions = {med_res['condition_count_dist'].get(0, 0):,}, 1 condition = {med_res['condition_count_dist'].get(1, 0):,}, 2+ conditions = {sum(v for k, v in med_res['condition_count_dist'].items() if k >= 2):,}.")
    add("")

    # 6. Correlation Findings
    add("-" * 88)
    add("6. CORRELATION FINDINGS (SUITABLE NUMERICAL VARIABLES ONLY)")
    add("-" * 88)
    add("Excluded from correlation matrix: SEQN (ID), survey weights/admin metadata, binary/categorical codes, constant columns, and >70% missing columns.")
    add("\nTop Positive Correlations with BMXBMI (excluding BMXWT & BMXHT):")
    for row in corr_res["bmi_top_positive"][:8]:
        add(f"  - {row['column']:<34}: Pearson r = {row['pearson_r']:+.4f}, Spearman rho = {row['spearman_rho']:+.4f} (n={row['n_pair']:,})")
    add("\nTop Negative Correlations with BMXBMI (excluding BMXWT & BMXHT):")
    for row in corr_res["bmi_top_negative"][:8]:
        add(f"  - {row['column']:<34}: Pearson r = {row['pearson_r']:+.4f}, Spearman rho = {row['spearman_rho']:+.4f} (n={row['n_pair']:,})")
    add("\nStrongest Pairwise Numerical Correlations (|r| >= 0.25 among core variables):")
    for c1, c2, r_val in corr_res["strong_core_pairs"][:15]:
        add(f"  - {c1} <-> {c2}: r = {r_val:+.4f}")
    add("")

    # 7. BMI and Lifestyle Relationship Observations
    add("-" * 88)
    add("7. BMI AND LIFESTYLE RELATIONSHIP OBSERVATIONS")
    add("-" * 88)
    add("- Gender & Age: Females and males have similar overall mean BMI, with BMI peaking in middle adulthood (ages 40-69) and tapering slightly in ages 70-80.")
    for g, st in demo_res["bmi_by_gender"].items():
        add(f"    * {g}: n={int(st['count']):,}, mean={st['mean']:.2f}, median={st['median']:.2f}")
    add("- Sedentary Behavior: Higher daily sitting time (PAD680 / Sedentary_Category) is positively associated with BMI:")
    for cat, st in pa_res["bmi_by_sedentary"].items():
        add(f"    * Sedentary {cat:<8}: n={int(st['count']):,}, mean={st['mean']:.2f}, median={st['median']:.2f}")
    add("- Physical Activity: Higher vigorous/moderate activity quartiles show lower mean/median BMI:")
    for q, st in pa_res["bmi_by_vig_quartile"].items():
        add(f"    * Vigorous PA {q:<12}: n={int(st['count']):,}, mean={st['mean']:.2f}, median={st['median']:.2f}")
    add("- Sleep Duration: Short sleep (<7h) exhibits slightly higher mean BMI than 7-9 Hours:")
    for cat, st in sleep_res["bmi_by_sleep_category"].items():
        add(f"    * Sleep {cat:<12}: n={int(st['count']):,}, mean={st['mean']:.2f}, median={st['median']:.2f}")
    add("- Dietary Intake & Special Diet: Single-day macronutrient totals show very weak linear correlation with cross-sectional BMI (reverse causation / under-reporting common in NHANES); however, participants reporting a special diet (DRQSDIET=1) have substantially higher BMI:")
    for k, st in rel_res["special_diet_bmi"].items():
        add(f"    * Special Diet {k:<22}: n={int(st['count']):,}, mean={st['mean']:.2f}, median={st['median']:.2f}")
    add("- Medical Conditions: BMI increases steadily with chronic condition burden and is notably higher among participants with gallbladder disease, congestive heart failure, arthritis, and liver conditions:")
    for g, st in rel_res["bmi_by_condition_group"].items():
        add(f"    * Condition Count {g:<3}: n={int(st['count']):,}, mean={st['mean']:.2f}, median={st['median']:.2f}")
    add("")

    # 8. Potential Data-Quality Issues
    add("-" * 88)
    add("8. POTENTIAL DATA-QUALITY ISSUES DISCOVERED DURING EDA")
    add("-" * 88)
    add("1) SAS Floating-Point Zero Representation (~5.397605346934028e-79) in Dietary Data:")
    add(f"   - {audit_info['sas_tiny_cols_count']} numeric columns in Training_dataset.csv contain ~5.3976e-79 instead of 0.0")
    add("     because Stage 04 used `5.397605e-79` exact float matching (which missed `5.397605346934028e-79`),")
    add("     and in SAS XPT files decoded by `pandas.read_sas`, ~5.3976e-79 represents exact zero intake (0.0).")
    add("     Example affected counts: DR1TKCAL=5, DR1TATOA=3,343, DR1TALCO=3,029, WTDR2D=414.")
    add("2) Zero-to-NaN Conversion Artifact in Physical Activity (Stage 07):")
    add("   - `07_clean_physical_activity.py` masked `abs(val) < 1e-70` as NaN, inadvertently turning valid 0-frequency")
    add("     activity responses in PAD790Q / PAD810Q into NaN rather than 0. Consequently, `Moderate_Activity_Minutes_Weekly`")
    add("     has min=0.19 (no zeros) and 22.27% missing, `Vigorous_Activity_Minutes_Weekly` has 55.85% missing, and")
    add("     `Total_Activity_Minutes_Weekly` (= Mod + Vig) is NaN whenever vigorous activity is missing (57.07% missing).")
    add("3) Residual NHANES Non-Response Codes (7 / 9 / 99) in Dietary Categorical Columns:")
    for col, counts in audit_info["residual_code_counts"].items():
        add(f"   - {col}: {counts} (Refused=7 / Don't know=9 or 99 still present as numeric codes)")
    add("4) Target Missingness & Survey Recall Non-Participation:")
    add(f"   - BMXBMI is missing for {bmi_res['n_missing']:,} of {len(raw_df):,} adults ({bmi_res['n_missing']/len(raw_df)*100:.2f}%).")
    add("   - Day 1 dietary variables are missing for ~38.3% and Day 2 for ~44.9% due to recall non-participation/unreliability.")
    add("5) Sleep Boundary Censoring & Age Top-Coding:")
    add(f"   - {audit_info['censored_sleep_count']} records have censored sleep values (2=<3h, 14=>=14h); {demo_res['age_topcoded_80_count']:,} adults are top-coded at age 80.")
    add("6) High Collinearity & Structural Skip-Pattern Missingness:")
    add("   - 81+ columns have >70% missingness (skip-pattern follow-ups and constant DRQSDT* flags); Day 1 & Day 2 fatty acids are highly collinear.")
    add("")

    # 9. Recommendations for Next ML Development Phase
    add("-" * 88)
    add("9. RECOMMENDATIONS FOR NEXT ML DEVELOPMENT PHASE (PREPROCESSING & MODELING)")
    add("-" * 88)
    add("1) Fix Encoding Artifacts in Preprocessing (Fit on Training Split Only):")
    add("   - Convert ~5.3976e-79 values in dietary columns to 0.0 (not NaN); convert residual NHANES codes (7/9/99) in")
    add("     DBQ095Z, DBD100, DRQSPREP, DR1STY, DRQSDIET, DR1_300, DR1TWSZ, DRD340, DRD360, DR2_300, DR2TWSZ to NaN.")
    add("   - Revisit PAQ zero-activity handling (or treat missing vigorous/moderate PA separately with missingness indicators)")
    add("     instead of dropping participants with NaN in `Total_Activity_Minutes_Weekly`.")
    add("2) Feature Filtering & Leakage Prevention:")
    add("   - Drop SEQN, survey weights (WTDRD1, WTDR2D), interview/admin columns (DR1EXMER, DR1DBIH, DR1DRSTZ, etc.),")
    add("     quality flags (Available_Condition_Responses), zero-variance columns, and >70% missing skip-pattern columns.")
    add("   - If predicting BMI or obesity class, exclude BMXWT and BMXHT (deterministic inputs to BMXBMI).")
    add("3) Feature Engineering & Skewness Handling:")
    add("   - Create 2-day mean nutrient intake (averaging Day 1 and Day 2 when both are reliable, falling back to Day 1)")
    add("     and energy-adjusted macronutrient ratios (% kcal from protein, carbs, fat, added sugar) + fiber per 1,000 kcal.")
    add("   - Apply log1p or robust scaling to heavily right-skewed continuous features (PA minutes, sodium, water, alcohol, nutrients).")
    add("   - Encode NHANES categoricals (RIAGENDR, DRQSDIET, Sedentary_Category, Sleep_Category, MCQ160* flags) cleanly")
    add("     rather than treating integer category codes as continuous linear features.")
    add("4) Missing Data Strategy:")
    add("   - For supervised BMI/risk models, evaluate on participants with observed BMXBMI and use median/mode or iterative")
    add("     imputation fit strictly on Training_dataset.csv, paired with explicit missingness indicator flags for dietary recall")
    add("     and vigorous activity participation.")
    add("=" * 88)

    SUMMARY_PATH.write_text("\n".join(lines), encoding="utf-8")


# ==============================================================================
# 13. MAIN PIPELINE EXECUTION
# ==============================================================================

def main() -> None:
    print("=" * 72)
    print("STAGE 14: EXPLORATORY DATA ANALYSIS (TRAINING DATASET ONLY)")
    print("=" * 72)

    raw_train, feature_meta = load_training_data()
    print(f"Loaded Training Dataset: {raw_train.shape[0]:,} rows x {raw_train.shape[1]} columns")

    work_df, audit_info = audit_and_prepare_working_copy(raw_train)
    col_groups = classify_columns(work_df, feature_meta)
    print(
        f"Audit: normalized {audit_info['sas_tiny_cols_count']} columns with ~5.3976e-79 -> 0.0; "
        f"flagged {len(audit_info['residual_code_counts'])} categorical columns with residual NHANES 7/9/99 codes."
    )

    print("Running Section A: BMI Analysis...")
    bmi_res = analyze_bmi(work_df)

    print("Running Section B: Demographic Analysis...")
    demo_res = analyze_demographics(work_df)

    print("Running Section C: Dietary Analysis...")
    diet_res = analyze_dietary(work_df)

    print("Running Section D: Physical Activity Analysis...")
    pa_res = analyze_physical_activity(work_df)

    print("Running Section E: Sleep Analysis...")
    sleep_res = analyze_sleep(work_df)

    print("Running Section F: Medical Condition Analysis...")
    med_res = analyze_medical(work_df)

    print("Running Section G: Missing Value Analysis...")
    miss_res = analyze_missingness(raw_train, work_df, feature_meta)

    print("Running Section H: Correlation Analysis...")
    corr_res = analyze_correlations(work_df, col_groups)

    print("Running Section I: BMI and Lifestyle Relationships...")
    rel_res = analyze_bmi_lifestyle_relationships(work_df)

    print("Writing EDA_summary.txt...")
    write_eda_summary(
        raw_df=raw_train,
        work_df=work_df,
        feature_meta=feature_meta,
        col_groups=col_groups,
        audit_info=audit_info,
        bmi_res=bmi_res,
        demo_res=demo_res,
        diet_res=diet_res,
        pa_res=pa_res,
        sleep_res=sleep_res,
        med_res=med_res,
        miss_res=miss_res,
        corr_res=corr_res,
        rel_res=rel_res,
    )

    print("\nEDA completed successfully!")
    print(f"Summary saved to : {SUMMARY_PATH}")
    print(f"Distributions    : {len(list(DIST_DIR.glob('*.png')))} PNGs in {DIST_DIR}")
    print(f"Correlations     : {len(list(CORR_DIR.glob('*.png')))} PNGs in {CORR_DIR}")
    print(f"Relationships    : {len(list(REL_DIR.glob('*.png')))} PNGs in {REL_DIR}")


if __name__ == "__main__":
    main()
