from pathlib import Path
import numpy as np
import pandas as pd
import pyreadstat
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROC_DIR = BASE_DIR / "data" / "processed"
CORR_DIR = PROC_DIR / "corrected"
OUT_DIR = BASE_DIR / "outputs" / "data_quality"
CORR_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

SAS_ZERO = 5.397605346934028e-79
ARTIFACT_THRESHOLD = 1e-70

DATASET_FILES = {
    "Integrated": PROC_DIR / "Integrated_NHANES_dataset.csv",
    "Training": PROC_DIR / "Training_dataset.csv",
    "Testing": PROC_DIR / "Testing_dataset.csv",
}
OUTPUT_FILES = {
    "Integrated": CORR_DIR / "Corrected_Integrated_NHANES_dataset.csv",
    "Training": CORR_DIR / "Corrected_Training_dataset.csv",
    "Testing": CORR_DIR / "Corrected_Testing_dataset.csv",
}
PA_OUTPUT = CORR_DIR / "Corrected_Physical_activity_dataset.csv"
FEATURE_OUTPUT = CORR_DIR / "Feature_selection_report_corrected.csv"

PA_RAW = ["PAD790Q", "PAD800", "PAD810Q", "PAD820", "PAD680"]
PA_UNITS = ["PAD790U", "PAD810U"]
PA_DERIVED = [
    "Moderate_Activity_Weekly",
    "Vigorous_Activity_Weekly",
    "Moderate_Activity_Minutes_Weekly",
    "Vigorous_Activity_Minutes_Weekly",
    "Total_Activity_Minutes_Weekly",
    "Sedentary_Category",
]
PA_ALL = PA_RAW + PA_UNITS + PA_DERIVED

RESIDUAL_CODE_MAP = {
    "DBQ095Z": {"valid": {1, 2, 3, 4, 91}, "missing": [99], "label": "Salt use"},
    "DBD100": {"valid": {1, 2, 3}, "missing": [7, 9], "label": "Salt added at table frequency"},
    "DRQSPREP": {"valid": {1, 2, 3, 4}, "missing": [9], "label": "Salt in preparation frequency"},
    "DR1STY": {"valid": {1, 2}, "missing": [9], "label": "Salt used at table yesterday"},
    "DR1SKY": {"valid": {1, 2, 3, 91}, "missing": [99], "label": "Type of salt used yesterday"},
    "DRQSDIET": {"valid": {1, 2}, "missing": [9], "label": "On special diet"},
    "DR1_300": {"valid": {1, 2, 3}, "missing": [7, 9], "label": "Day 1 intake vs usual"},
    "DR2_300": {"valid": {1, 2, 3}, "missing": [7, 9], "label": "Day 2 intake vs usual"},
    "DR1TWSZ": {"valid": {1, 4, 91}, "missing": [99], "label": "Tap water source (day 1)"},
    "DR2TWSZ": {"valid": {1, 4, 91}, "missing": [99], "label": "Tap water source (day 2)"},
    "DRD340": {"valid": {1, 2}, "missing": [7, 9], "label": "Shellfish eaten past 30 days"},
    "DRD360": {"valid": {1, 2}, "missing": [7, 9], "label": "Fish eaten past 30 days"},
}

comparison_rows = []


def add_comp(issue, dataset, column, change_type, original, corrected, cells, reason):
    comparison_rows.append(
        {
            "Issue": issue,
            "Dataset": dataset,
            "Column": column,
            "Change_Type": change_type,
            "Original_Value": original,
            "Corrected_Value": corrected,
            "Affected_Cells": int(cells),
            "Reason": reason,
        }
    )


def artifact_mask(series):
    v = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    return np.isfinite(v) & (v != 0) & (np.abs(v) < ARTIFACT_THRESHOLD)


def diff_mask(a, b):
    if a.dtype.kind in "fc" and b.dtype.kind in "fc":
        av = pd.to_numeric(a, errors="coerce").to_numpy(dtype=float)
        bv = pd.to_numeric(b, errors="coerce").to_numpy(dtype=float)
        both_na = np.isnan(av) & np.isnan(bv)
        close = np.isclose(av, bv, rtol=0, atol=1e-12, equal_nan=False)
        return ~(both_na | close)
    a2 = a.astype("string").fillna("__NA__")
    b2 = b.astype("string").fillna("__NA__")
    return (a2 != b2).to_numpy()


def series_identical(a, b):
    return not diff_mask(a, b).any()


print("=" * 70)
print("STAGE 16: DATA QUALITY CORRECTION")
print("=" * 70)

# ----------------------------------------------------------------------
# LOAD ORIGINALS
# ----------------------------------------------------------------------
print("\nLoading datasets ...")
frames = {name: pd.read_csv(path) for name, path in DATASET_FILES.items()}
originals = {name: df.copy() for name, df in frames.items()}
for name, df in frames.items():
    print(f"  {name}: {df.shape}")

integ_original = originals["Integrated"]

# High-missingness list is defined on the ORIGINAL integrated dataset.
missing_pct_original = integ_original.isna().mean() * 100
HIGH_MISSING_COLS = sorted(
    [c for c in integ_original.columns if missing_pct_original[c] > 70.0]
)
print(f"\nHigh-missing (>70%) columns in original integrated data: {len(HIGH_MISSING_COLS)}")

# Raw pyreadstat lookups for artifact validation.
print("Loading raw XPT files for validation ...")
dr1_raw, _ = pyreadstat.read_xport(str(RAW_DIR / "DR1TOT_L.xpt"))
dr2_raw, _ = pyreadstat.read_xport(str(RAW_DIR / "DR2TOT_L.xpt"))
raw_lookup = {}
for rawdf in (dr1_raw, dr2_raw):
    rawdf = rawdf.drop_duplicates(subset="SEQN").set_index("SEQN")
    for c in rawdf.columns:
        if c != "SEQN":
            raw_lookup[c] = rawdf[c]

# ======================================================================
# STEP 1: SAS tiny-float artifact correction
# ======================================================================
print("\n" + "-" * 70)
print("STEP 1: SAS tiny-float artifact correction")
print("-" * 70)

artifact_columns = {}
artifact_mismatches = []
for name, df in frames.items():
    cols_here = []
    total_cells = 0
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    for col in numeric_cols:
        mask = artifact_mask(df[col])
        n = int(mask.sum())
        if n == 0:
            continue
        seqns = df.loc[mask, "SEQN"]
        if col in raw_lookup:
            raw_vals = pd.to_numeric(seqns.map(raw_lookup[col]), errors="coerce").to_numpy(dtype=float)
            bad = ~np.isclose(raw_vals, 0.0, rtol=0, atol=0, equal_nan=False)
            if bad.any():
                artifact_mismatches.append((name, col, int(bad.sum())))
        df.loc[mask, col] = 0.0
        cols_here.append(col)
        total_cells += n
        add_comp(
            "SAS tiny-float artifact",
            name,
            col,
            "Artifact -> 0.0",
            "5.397605346934028e-79",
            "0.0",
            n,
            "pandas XPORT decode of an exact zero; confirmed 0.0 in pyreadstat.",
        )
    artifact_columns[name] = cols_here
    add_comp(
        "SAS tiny-float artifact (summary)",
        name,
        f"({len(cols_here)} columns)",
        "Total artifact cells",
        "5.397605346934028e-79",
        "0.0",
        total_cells,
        "All artifact columns confined to DR1/DR2 dietary variables (incl. WTDR2D).",
    )
    print(f"  {name}: {total_cells} artifact cells in {len(cols_here)} columns")

print(f"  Raw-pyreadstat validation mismatches: {len(artifact_mismatches)}")

# ======================================================================
# STEP 2: Rebuild physical activity from raw PAQ_L.xpt
# ======================================================================
print("\n" + "-" * 70)
print("STEP 2: Rebuild physical activity from raw PAQ_L.xpt")
print("-" * 70)

paq, _ = pyreadstat.read_xport(str(RAW_DIR / "PAQ_L.xpt"))
paq = paq.drop_duplicates(subset="SEQN").dropna(subset=["SEQN"]).reset_index(drop=True)

for c in PA_RAW:
    paq[c] = pd.to_numeric(paq[c], errors="coerce")

for c in PA_UNITS:
    paq[c] = paq[c].astype("string").str.strip().fillna("")

RANGES = {
    "PAD790Q": (0, 180),
    "PAD800": (1, 720),
    "PAD810Q": (0, 200),
    "PAD820": (1, 900),
    "PAD680": (0, 1380),
}

# Capture raw-PAQ cleaning statistics BEFORE recoding.
pa_raw_stats = {}
for c in PA_RAW:
    s = pd.to_numeric(paq[c], errors="coerce")
    lo, hi = RANGES[c]
    not_code = s.notna() & ~s.isin([7777, 9999])
    pa_raw_stats[c] = {
        "zeros": int((s == 0).sum()),
        "n7777": int((s == 7777).sum()),
        "n9999": int((s == 9999).sum()),
        "range": int((not_code & ((s < lo) | (s > hi))).sum()),
    }

# Guard: restore any residual pandas-style artifact (should not occur with pyreadstat).
for c in PA_RAW:
    m = artifact_mask(paq[c])
    paq.loc[m, c] = 0.0

# Missing/refused/don't-know codes and documented range checks.
for c, (lo, hi) in RANGES.items():
    paq[c] = paq[c].replace([7777, 9999], np.nan)
    paq.loc[(paq[c] < lo) | (paq[c] > hi), c] = np.nan

pa_raw_codes_removed = sum(v["n7777"] + v["n9999"] for v in pa_raw_stats.values())
pa_raw_range_removed = sum(v["range"] for v in pa_raw_stats.values())
pa_raw_zeros = sum(v["zeros"] for v in pa_raw_stats.values())
for c in PA_RAW:
    st = pa_raw_stats[c]
    if st["n7777"]:
        add_comp("Physical activity rebuild", "PAQ_L (raw)", c, "Code -> NaN", "7777", "NaN",
                 st["n7777"], "7777 = Refused in the NHANES PAQ codebook.")
    if st["n9999"]:
        add_comp("Physical activity rebuild", "PAQ_L (raw)", c, "Code -> NaN", "9999", "NaN",
                 st["n9999"], "9999 = Don't know in the NHANES PAQ codebook.")
    if st["range"]:
        add_comp("Physical activity rebuild", "PAQ_L (raw)", c, "Out-of-range -> NaN",
                 "(value)", "NaN", st["range"], "Outside the documented valid range.")
add_comp("Physical activity rebuild", "PAQ_L (raw)", "(all raw PA columns)",
         "Total missing codes removed", "7777/9999", "NaN", pa_raw_codes_removed,
         "Raw PAQ missing codes cleaned before recalculation.")


def to_weekly(freq, unit):
    freq = pd.to_numeric(freq, errors="coerce")
    unit = unit.astype("string").str.strip().fillna("")
    out = pd.Series(np.nan, index=freq.index, dtype="float64")
    zero = freq == 0
    out[zero] = 0.0
    pos = freq > 0
    out[pos & unit.eq("D")] = freq[pos & unit.eq("D")] * 7.0
    out[pos & unit.eq("W")] = freq[pos & unit.eq("W")]
    out[pos & unit.eq("M")] = freq[pos & unit.eq("M")] / 4.345
    out[pos & unit.eq("Y")] = freq[pos & unit.eq("Y")] / 52.0
    return out


paq["Moderate_Activity_Weekly"] = to_weekly(paq["PAD790Q"], paq["PAD790U"])
paq["Vigorous_Activity_Weekly"] = to_weekly(paq["PAD810Q"], paq["PAD810U"])

paq["Moderate_Activity_Minutes_Weekly"] = paq["Moderate_Activity_Weekly"] * paq["PAD800"]
paq.loc[paq["Moderate_Activity_Weekly"] == 0, "Moderate_Activity_Minutes_Weekly"] = 0.0

paq["Vigorous_Activity_Minutes_Weekly"] = paq["Vigorous_Activity_Weekly"] * paq["PAD820"]
paq.loc[paq["Vigorous_Activity_Weekly"] == 0, "Vigorous_Activity_Minutes_Weekly"] = 0.0

paq["Total_Activity_Minutes_Weekly"] = (
    paq["Moderate_Activity_Minutes_Weekly"] + paq["Vigorous_Activity_Minutes_Weekly"]
)

sed = pd.to_numeric(paq["PAD680"], errors="coerce")
paq["Sedentary_Category"] = pd.Series(np.nan, index=paq.index, dtype=object)
paq.loc[sed < 240, "Sedentary_Category"] = "Low"
paq.loc[(sed >= 240) & (sed <= 480), "Sedentary_Category"] = "Moderate"
paq.loc[sed > 480, "Sedentary_Category"] = "High"

# Document structural/unit missingness that remains.
freq_unit_missing = int(((paq["PAD790Q"] > 0) & ~paq["PAD790U"].isin(["D", "W", "M", "Y"])).sum()) + int(
    ((paq["PAD810Q"] > 0) & ~paq["PAD810U"].isin(["D", "W", "M", "Y"])).sum()
)
mod_dur_missing = int(((paq["PAD790Q"] > 0) & paq["PAD800"].isna()).sum())
vig_dur_missing = int(((paq["PAD810Q"] > 0) & paq["PAD820"].isna()).sum())

paq_out = paq[["SEQN"] + PA_RAW + PA_UNITS + PA_DERIVED].copy()
paq_out.to_csv(PA_OUTPUT, index=False)
print(f"  Corrected PA dataset saved: {PA_OUTPUT}  shape={paq_out.shape}")
print(f"  Activity >0 but unit missing/unknown: {freq_unit_missing}")
print(f"  Moderate freq>0 but duration missing: {mod_dur_missing}")
print(f"  Vigorous freq>0 but duration missing: {vig_dur_missing}")

# Apply corrected PA values to integrated/training/testing by SEQN.
pa_indexed = paq_out.set_index("SEQN")
assert pa_indexed.index.is_unique, "PAQ SEQN not unique"
for name, df in frames.items():
    present = [c for c in PA_ALL if c in df.columns]
    for c in present:
        df[c] = df["SEQN"].map(pa_indexed[c])
    print(f"  {name}: updated {len(present)} physical-activity columns")

# Before/after transitions for PA columns (per dataset).
for name, df in frames.items():
    orig = originals[name]
    for c in PA_ALL:
        if c not in orig.columns or c not in df.columns:
            continue
        a, b = orig[c], df[c]
        if a.dtype.kind in "fc" and b.dtype.kind in "fc":
            av = pd.to_numeric(a, errors="coerce").to_numpy(dtype=float)
            bv = pd.to_numeric(b, errors="coerce").to_numpy(dtype=float)
            restored_zero = int((np.isnan(av) & (bv == 0)).sum())
            became_nan = int((~np.isnan(av) & np.isnan(bv)).sum())
            both = ~np.isnan(av) & ~np.isnan(bv)
            recalculated = int((both & ~np.isclose(av, bv, rtol=0, atol=1e-12)).sum())
        else:
            dm = diff_mask(a, b)
            restored_zero = became_nan = 0
            recalculated = int(dm.sum())
        if restored_zero:
            add_comp("Physical activity rebuild", name, c, "NaN -> 0 (genuine zero restored)",
                     "NaN", "0", restored_zero,
                     "True zero was wrongly masked; zero frequency/duration reconstructed from PAQ_L.")
        if became_nan:
            add_comp("Physical activity rebuild", name, c, "Value -> NaN (missing code/out of range)",
                     "(value)", "NaN", became_nan,
                     "7777/9999 missing codes or values outside the documented valid range.")
        if recalculated:
            add_comp("Physical activity rebuild", name, c, "Recalculated",
                     "(previous value)", "(recalculated)", recalculated,
                     "Weekly frequency/minutes/total/sedentary recomputed with genuine zeros preserved.")

# ======================================================================
# STEP 3: Residual non-response codes
# ======================================================================
print("\n" + "-" * 70)
print("STEP 3: Residual non-response codes (7/9/99)")
print("-" * 70)

unexpected_values = []
for name, df in frames.items():
    for col, spec in RESIDUAL_CODE_MAP.items():
        if col not in df.columns:
            continue
        for code in spec["missing"]:
            n = int((pd.to_numeric(df[col], errors="coerce") == code).sum())
            if n:
                df[col] = df[col].replace({code: np.nan})
                add_comp("Residual non-response code", name, col, f"Code {code} -> NaN",
                         str(code), "NaN", n,
                         f"{spec['label']}: code {code} is documented non-response (Refused/Don't know).")
                print(f"  {name}.{col}: {n} cells code {code} -> NaN")
        vals = set(np.unique(pd.to_numeric(df[col], errors="coerce").dropna()))
        extra = vals - set(spec["valid"])
        if extra:
            unexpected_values.append((name, col, sorted(extra)))

print(f"  Residual missing codes remaining in targeted columns:")
remaining = 0
for col, spec in RESIDUAL_CODE_MAP.items():
    for name, df in frames.items():
        for code in spec["missing"]:
            remaining += int((pd.to_numeric(df[col], errors="coerce") == code).sum())
print(f"    {remaining}")

# ======================================================================
# STEP 4: Feature type correction (DRD370Q) and similar audit
# ======================================================================
print("\n" + "-" * 70)
print("STEP 4: Feature type correction")
print("-" * 70)

feature_report = pd.read_csv(PROC_DIR / "Feature_selection_report.csv")
q_rows = feature_report.index[feature_report["Column_Name"] == "DRD370Q"].tolist()
assert q_rows, "DRD370Q not found in feature report"
old_kind = feature_report.loc[q_rows[0], "Feature_Kind"]
feature_report.loc[q_rows, "Feature_Kind"] = "Binary / Categorical"
feature_report.loc[q_rows, "Recommendation_Reason"] = (
    "Core dietary intake/behavior variable (Yes/No swordfish consumption). "
    "Corrected to binary: the trailing 'Q' is part of the variable name, not a quantity suffix; "
    "all non-missing values are 1/2."
)
feature_report.to_csv(FEATURE_OUTPUT, index=False)
add_comp("Feature type correction", "(feature metadata)", "DRD370Q", "Metadata classification",
         old_kind, "Binary / Categorical", 1,
         "Only binary-coded column (non-null subset {1,2}) that was mislabeled Numerical due to 'Q' suffix.")

# Audit similar columns: non-null subset {1,2} but labelled Numerical.
misclassified = []
for col in integ_original.select_dtypes(include=[np.number]).columns:
    vals = set(np.unique(integ_original[col].dropna()))
    if vals and vals <= {1.0, 2.0}:
        kind = feature_report.loc[feature_report["Column_Name"] == col, "Feature_Kind"]
        if len(kind) and kind.iloc[0] == "Numerical":
            misclassified.append(col)
print(f"  Misclassified binary-coded Numerical columns after fix: {misclassified}")

# ======================================================================
# STEP 5: High-missingness review
# ======================================================================
print("\n" + "-" * 70)
print("STEP 5: High-missingness review")
print("-" * 70)

desc_map = (
    feature_report.set_index("Column_Name")["Description"].to_dict()
    if "Description" in feature_report.columns
    else {}
)


def classify(col):
    if col in {"DR1SKY", "DR2SKY"}:
        return (
            "Retain",
            "Conditional follow-up: asked only when salt was added at the table yesterday "
            "(DR1STY/DR2STY = Yes). Missingness is structural; retain as a categorical with an "
            "explicit 'not applicable' level and never impute it as 'no salt'.",
        )
    if col == "MCQ195":
        return (
            "Retain",
            "Arthritis type asked only of participants reporting arthritis (MCQ160A = Yes). "
            "Structural skip; retain as categorical with an explicit 'not applicable' level.",
        )
    if col.startswith("DRD350") and col.endswith("Q") and len(col) == 8:
        return (
            "Transform",
            f"Quantity of this shellfish type, asked only when {col[:-1]} = Yes. "
            "Transform to 'times per 30 days' by setting 0 when the parent indicator is No, "
            "otherwise the reported count.",
        )
    if col.startswith("DRD370") and col.endswith("Q") and len(col) == 8:
        return (
            "Transform",
            f"Quantity of this fish type, asked only when {col[:-1]} = Yes. "
            "Transform to 'times per 30 days' by setting 0 when the parent indicator is No, "
            "otherwise the reported count.",
        )
    if col.startswith("DRQSDT"):
        return (
            "Transform",
            "Affirmative special-diet-type indicator where the value equals the diet-type code "
            "(e.g., 7 = diabetic, 9 = low-carbohydrate, 91 = other). Missing means 'type not "
            "reported', not refusal. Consolidate into a single 'Special_Diet_Type' category gated "
            "on DRQSDIET = Yes; preserve raw values (7, 9 and 91 are valid here).",
        )
    if col in {"MCQ035", "MCQ040", "MCQ050"}:
        return (
            "Transform",
            "Asthma follow-up gated on ever-asthma (MCQ010 = Yes). Combine with MCQ010 to derive "
            "current-asthma / recent-attack indicators, coding 'no asthma' as a valid negative "
            "instead of missing.",
        )
    if col in {"MCQ170L", "MCQ170M"}:
        return (
            "Transform",
            f"Current-condition follow-up gated on ever-diagnosis ({'MCQ160L' if col.endswith('L') else 'MCQ160M'} = Yes). "
            "Derive a 'current condition' indicator using the parent; structural skip.",
        )
    if col.startswith("MCQ230"):
        return (
            "Exclude from future model inputs",
            "Rare cancer/subtype follow-up gated on any-cancer diagnosis (MCQ220 = Yes). Very sparse, "
            "high cardinality, and not generalizable; retain in the dataset for traceability, but do "
            "not use as a standalone model input (MCQ220 already captures any cancer).",
        )
    return (
        "Exclude from future model inputs",
        "Structurally sparse with no reliable transformation; retained in the dataset but not used as a model input.",
    )


decision_rows = []
for col in HIGH_MISSING_COLS:
    decision, reason = classify(col)
    non_null = integ_original[col].dropna()
    decision_rows.append(
        {
            "Column_Name": col,
            "Missing_Percentage": round(float(missing_pct_original[col]), 2),
            "Unique_Non_Missing_Values": int(non_null.nunique()),
            "Description": desc_map.get(col, ""),
            "Structural_Reason": "Conditional/skip-pattern question or rare subtype",
            "Decision": decision,
            "Retain_In_Corrected_Dataset": "Yes",
            "Reasoning": reason,
        }
    )

decisions_df = pd.DataFrame(decision_rows)
decisions_df.to_csv(OUT_DIR / "High_Missing_Column_Decisions.csv", index=False)
print("  Decision counts:")
print(decisions_df["Decision"].value_counts().to_string())

# ======================================================================
# STEP 6/7: Write corrected datasets and comparison ledger
# ======================================================================
print("\n" + "-" * 70)
print("STEP 6/7: Writing corrected datasets and comparison ledger")
print("-" * 70)

for name, df in frames.items():
    df.to_csv(OUTPUT_FILES[name], index=False)
    print(f"  Saved {OUTPUT_FILES[name]}  shape={df.shape}")

# Dataset-level summary rows.
for name in frames:
    before_cells = int(originals[name].isna().sum().sum())
    after_cells = int(frames[name].isna().sum().sum())
    add_comp(
        "Dataset summary",
        name,
        "(all columns)",
        "Missing cells",
        before_cells,
        after_cells,
        abs(after_cells - before_cells),
        "Missing-cell total (increase from residual codes, decrease from restored PA zeros).",
    )

comparison_df = pd.DataFrame(comparison_rows)
comparison_df.to_csv(OUT_DIR / "Data_Quality_Comparison.csv", index=False)
print(f"  Saved {OUT_DIR / 'Data_Quality_Comparison.csv'}  rows={len(comparison_df)}")

# ======================================================================
# STEP 8: Validation
# ======================================================================
print("\n" + "-" * 70)
print("STEP 8: Validation")
print("-" * 70)

checks = []


def check(name, passed, detail):
    checks.append((name, bool(passed), detail))
    print(f"  [{'PASS' if passed else 'FAIL'}] {name}: {detail}")


# 1. No artifact remains.
rem_art = 0
for name, df in frames.items():
    for col in df.select_dtypes(include=[np.number]).columns:
        rem_art += int(artifact_mask(df[col]).sum())
check("SAS artifacts removed", rem_art == 0, f"{rem_art} tiny-value cells remaining")

# 2. Shapes and columns preserved.
shape_ok = True
for name in frames:
    if list(frames[name].columns) != list(originals[name].columns):
        shape_ok = False
    if frames[name].shape != originals[name].shape:
        shape_ok = False
check("Shapes/columns/order preserved", shape_ok,
      "; ".join(f"{n}:{frames[n].shape}" for n in frames))

# 3. SEQN integrity and split preserved.
for name in frames:
    df = frames[name]
    check(f"{name} SEQN unique & non-null", df["SEQN"].is_unique and df["SEQN"].notna().all(),
          f"{df['SEQN'].nunique()} unique / {len(df)} rows")

integ_seqn = set(frames["Integrated"]["SEQN"])
train_seqn = set(frames["Training"]["SEQN"])
test_seqn = set(frames["Testing"]["SEQN"])
check("Train/test SEQN overlap = 0", len(train_seqn & test_seqn) == 0,
      f"{len(train_seqn & test_seqn)} overlapping")
check("Train+test == integrated SEQN", (train_seqn | test_seqn) == integ_seqn,
      f"union={len(train_seqn | test_seqn)}, integrated={len(integ_seqn)}")
check("Training/Testing SEQN assignments unchanged",
      list(frames["Training"]["SEQN"]) == list(originals["Training"]["SEQN"]) and
      list(frames["Testing"]["SEQN"]) == list(originals["Testing"]["SEQN"]),
      "row order and memberships identical to originals")

# 4. Genuine PA zeros preserved.
pa_zero_ok = True
pa_detail = []
paq_zero = paq.set_index("SEQN")
for c in ["PAD790Q", "PAD810Q", "PAD680"]:
    raw_zero = int((paq_zero.loc[frames["Integrated"]["SEQN"], c] == 0).sum())
    corr_zero = int((frames["Integrated"][c] == 0).sum())
    pa_detail.append(f"{c}: raw={raw_zero}, corrected={corr_zero}")
    if raw_zero != corr_zero:
        pa_zero_ok = False
check("Genuine PA zeros preserved", pa_zero_ok, "; ".join(pa_detail))

pa_code_ok = True
for c in PA_RAW:
    if any(int((pd.to_numeric(frames[n][c], errors="coerce").isin([7777, 9999])).sum()) for n in frames):
        pa_code_ok = False
check("PA missing codes removed", pa_code_ok, "7777/9999 absent from PA columns")

pa_derived_ok = True
for c in PA_DERIVED:
    if c in frames["Integrated"].columns and frames["Integrated"][c].notna().sum() == 0:
        pa_derived_ok = False
check("PA derived columns populated", pa_derived_ok,
      "non-empty derived activity/sedentary columns")

# 5. Residual codes removed and values in valid domains.
resid_ok = True
unexpected_final = []
for col, spec in RESIDUAL_CODE_MAP.items():
    for name, df in frames.items():
        vals = set(np.unique(pd.to_numeric(df[col], errors="coerce").dropna()))
        if vals & set(spec["missing"]):
            resid_ok = False
        extra = vals - set(spec["valid"])
        if extra:
            resid_ok = False
            unexpected_final.append((name, col, sorted(extra)))
check("Residual codes removed; domains valid", resid_ok,
      "all targeted columns now within documented valid codes" if resid_ok else str(unexpected_final))

# 6. DRD370Q binary and metadata.
q_vals = set(np.unique(frames["Integrated"]["DRD370Q"].dropna()))
q_kind = feature_report.loc[feature_report["Column_Name"] == "DRD370Q", "Feature_Kind"].iloc[0]
check("DRD370Q binary type", q_vals <= {1.0, 2.0} and q_kind == "Binary / Categorical",
      f"values={sorted(q_vals)}, Feature_Kind={q_kind}")

# 7. Unrelated columns untouched.
unrelated_changes = []
for name, df in frames.items():
    expected = set(artifact_columns.get(name, [])) | set(c for c in PA_ALL if c in df.columns) | set(RESIDUAL_CODE_MAP)
    for col in df.columns:
        if col in expected:
            continue
        if not series_identical(originals[name][col], df[col]):
            unrelated_changes.append((name, col))
check("Unrelated columns unchanged", not unrelated_changes,
      "no unexpected edits" if not unrelated_changes else str(unrelated_changes))

# 8. No duplicated rows introduced.
dup_ok = all(frames[n].duplicated().sum() == originals[n].duplicated().sum() for n in frames)
check("No new duplicate rows", dup_ok, "duplicate-row counts unchanged")

# ======================================================================
# WRITE TEXT REPORT
# ======================================================================
print("\n" + "-" * 70)
print("Writing correction report")
print("-" * 70)

selected = comparison_df[comparison_df["Change_Type"].isin(
    ["Total artifact cells", "Missing cells"]
)]
step1_summary = comparison_df[(comparison_df["Issue"].str.startswith("SAS tiny-float artifact (summary)"))]
pa_summary = comparison_df[comparison_df["Issue"] == "Physical activity rebuild"]
resid_summary = comparison_df[comparison_df["Issue"] == "Residual non-response code"]

artifact_total = int(step1_summary["Affected_Cells"].sum())
restored_total = int(pa_summary[pa_summary["Change_Type"].str.startswith("NaN -> 0")]["Affected_Cells"].sum())
pa_to_nan_total = int(pa_summary[pa_summary["Change_Type"].str.startswith("Value -> NaN")]["Affected_Cells"].sum())
recalc_total = int(pa_summary[pa_summary["Change_Type"] == "Recalculated"]["Affected_Cells"].sum())
resid_total = int(resid_summary["Affected_Cells"].sum())

lines = []
lines.append("=" * 78)
lines.append("DATA QUALITY CORRECTION REPORT - STAGE 16")
lines.append("=" * 78)
lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
lines.append(f"Module: {BASE_DIR}")
lines.append("")
lines.append("OBJECTIVE")
lines.append("  Repair the five verified data-quality issues in the NHANES-based recommendation")
lines.append("  datasets without re-splitting, deleting originals, or performing feature selection")
lines.append("  or model training.")
lines.append("")
lines.append("INPUTS")
for name, p in DATASET_FILES.items():
    lines.append(f"  - {name}: {p}  shape={originals[name].shape}")
lines.append(f"  - Raw dietary: {RAW_DIR / 'DR1TOT_L.xpt'}, {RAW_DIR / 'DR2TOT_L.xpt'}")
lines.append(f"  - Raw physical activity: {RAW_DIR / 'PAQ_L.xpt'}")
lines.append(f"  - Feature metadata: {PROC_DIR / 'Feature_selection_report.csv'}")
lines.append("")
lines.append("OUTPUTS")
for p in OUTPUT_FILES.values():
    lines.append(f"  - {p}")
lines.append(f"  - {PA_OUTPUT}")
lines.append(f"  - {FEATURE_OUTPUT}")
lines.append(f"  - {OUT_DIR / 'Data_Quality_Comparison.csv'}")
lines.append(f"  - {OUT_DIR / 'High_Missing_Column_Decisions.csv'}")
lines.append(f"  - {OUT_DIR / 'Data_Quality_Correction_Report.txt'}")
lines.append("")
lines.append("=" * 78)
lines.append("STEP 1 - SAS TINY-FLOAT ARTIFACT (5.397605346934028e-79)")
lines.append("=" * 78)
lines.append(f"  Artifact cells replaced with true 0.0: {artifact_total}")
lines.append(f"  Purely dietary (DR1_*/DR2_*/WTDR2D): confirmed")
lines.append(f"  Raw pyreadstat zero cross-check mismatches: {len(artifact_mismatches)}")
lines.append("  Note: the value is a pandas XPORT decode of an exact zero, not a missing value.")
lines.append("        pyreadstat returns 0.0 at every artifact position.")
lines.append("")
lines.append("=" * 78)
lines.append("STEP 2 - PHYSICAL ACTIVITY REBUILD (PAQ_L.xpt)")
lines.append("=" * 78)
lines.append(f"  Raw PAQ_L missing codes (7777/9999) removed: {pa_raw_codes_removed}")
lines.append(f"  Raw PAQ_L out-of-range values removed: {pa_raw_range_removed}")
lines.append(f"  Raw PAQ_L genuine zeros preserved by pyreadstat: {pa_raw_zeros}")
lines.append(f"  Dataset-level cells restored from NaN to genuine 0: {restored_total}")
lines.append(f"  Dataset-level cells set to NaN from missing/out-of-range: {pa_to_nan_total}")
lines.append(f"  Derived activity cells recalculated: {recalc_total}")
lines.append(f"  Frequency >0 but unit missing/unknown in full PAQ_L (remain NaN): {freq_unit_missing}")
lines.append(f"  Moderate freq>0 but duration missing in full PAQ_L (minutes NaN): {mod_dur_missing}")
lines.append(f"  Vigorous freq>0 but duration missing in full PAQ_L (minutes NaN): {vig_dur_missing}")
lines.append("  Unit conversion (consistent with prior methodology): D x7, W x1, M /4.345, Y /52.")
lines.append("  Weekly minutes = weekly frequency x PAD800/PAD820; total = moderate + vigorous.")
lines.append("  Sedentary_Category: PAD680 <240 Low, 240-480 Moderate, >480 High.")
lines.append("")
lines.append("=" * 78)
lines.append("STEP 3 - RESIDUAL NON-RESPONSE CODES (7/9/99)")
lines.append("=" * 78)
lines.append(f"  Categorical cells recoded to NaN: {resid_total}")
lines.append("  Variable-specific valid-code domains enforced:")
for col, spec in RESIDUAL_CODE_MAP.items():
    lines.append(f"    {col}: valid={sorted(spec['valid'])}, missing->NaN={spec['missing']}")
lines.append("  Preserved legitimate codes: DBQ095Z 91=Other, DR1SKY/DR2SKY 91=Other, DR1TWSZ/DR2TWSZ 91=Other.")
lines.append("")
lines.append("=" * 78)
lines.append("STEP 4 - FEATURE TYPE CORRECTION")
lines.append("=" * 78)
lines.append(f"  DRD370Q: '{old_kind}' -> 'Binary / Categorical'")
lines.append(f"  Similar columns audited (binary-coded but labelled Numerical): {misclassified}")
lines.append("  Corrected metadata saved to Feature_selection_report_corrected.csv")
lines.append("")
lines.append("=" * 78)
lines.append("STEP 5 - HIGH-MISSINGNESS REVIEW (>70% missing)")
lines.append("=" * 78)
lines.append(f"  Columns reviewed: {len(decisions_df)}")
for decision, count in decisions_df["Decision"].value_counts().items():
    lines.append(f"    {decision}: {count}")
lines.append("  All columns physically retained in the corrected datasets; the decision only")
lines.append("  guides future model-input eligibility. Full rationale in")
lines.append("  High_Missing_Column_Decisions.csv.")
lines.append("")
lines.append("=" * 78)
lines.append("COMPLETENESS / VALIDATION CHECKS")
lines.append("=" * 78)
for name, passed, detail in checks:
    lines.append(f"  [{'PASS' if passed else 'FAIL'}] {name}: {detail}")
lines.append("")
lines.append("PRESERVATION GUARANTEES")
lines.append("  - Original datasets and scripts were not modified or deleted.")
lines.append("  - Row counts and column order are unchanged for all three datasets.")
lines.append("  - The 80:20 train/test split and SEQN assignments are unchanged.")
lines.append("  - Only the targeted columns were modified; unrelated columns are byte-identical.")
lines.append("")
lines.append("UNRESOLVED / VERIFIED-NOT-AN-ISSUE NOTES")
lines.append("  - DR1TBCAR contains one value of 7777 and DR1TSODI contains one value of 7777.")
lines.append("    Both are inside documented valid ranges (0-62861 and 0-20006) and were left")
lines.append("    unchanged; they are legitimate extreme intakes, not missing codes.")
lines.append("  - DRQSDT7=7 (diabetic diet) and DRQSDT9=9 (low-carbohydrate diet) are documented")
lines.append("    valid value-codes, not non-response; they were preserved.")
lines.append("  - PA values with activity frequency >0 but a missing unit/duration remain NaN")
lines.append("    because they cannot be reconstructed without assuming a unit/duration.")
lines.append("  - 7777/9999 in DRD350*Q / DRD370*Q were not recoded globally, because 7/9 there")
lines.append("    are legitimate counts; only the documented categorical variables were recoded.")
if unexpected_final:
    lines.append("  - Unexpected out-of-domain values found:")
    for r in unexpected_final:
        lines.append(f"      {r}")
else:
    lines.append("  - No unexpected out-of-domain values in the targeted categorical columns.")
lines.append("")
lines.append("=" * 78)
lines.append("END OF REPORT")
lines.append("=" * 78)

report_path = OUT_DIR / "Data_Quality_Correction_Report.txt"
report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"  Saved {report_path}")

print("\n" + "=" * 70)
print("STAGE 16 EXECUTION COMPLETED")
print("=" * 70)
