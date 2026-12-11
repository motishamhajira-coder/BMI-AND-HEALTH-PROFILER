"""Temporary diagnostics for Stage 15. Not part of the pipeline."""
from pathlib import Path
import numpy as np
import pandas as pd
import pyreadstat

BASE = Path(__file__).resolve().parents[1]
RAW = BASE / "data" / "raw"
PROC = BASE / "data" / "processed"
OUT = BASE / "outputs" / "data_quality"
OUT.mkdir(parents=True, exist_ok=True)

SAS_ZERO = 5.397605346934028e-79
# Stage 04 used this truncated literal, which does not match the full value.
SAS_TRUNC = 5.397605e-79

lines = []

def log(msg=""):
    print(msg)
    lines.append(str(msg))

# ---------------------------------------------------------------------------
# 1. Value labels for suspect dietary categoricals
# ---------------------------------------------------------------------------
suspect = [
    "DBQ095Z", "DBD100", "DRQSPREP", "DR1STY", "DR1SKY", "DRQSDIET",
    "DR1_300", "DR1TWSZ", "DRD340", "DRD360", "DR2_300", "DR2TWSZ",
    "DR2STY", "DR2SKY", "DRD370Q", "DRD370A", "DRD370AQ", "DRD350A",
    "DRD350AQ", "DR1DRSTZ",
]

log("=" * 80)
log("VALUE LABELS FROM XPT (pyreadstat)")
log("=" * 80)

for fname in ["DR1TOT_L.xpt", "DR2TOT_L.xpt"]:
    _, meta = pyreadstat.read_xport(RAW / fname, metadataonly=True)
    labels = meta.variable_value_labels or {}
    names = meta.column_names
    col_labels = meta.column_names_to_labels or {}
    log(f"\n## {fname} columns={len(names)}")
    for col in suspect:
        if col in names:
            log(f"  {col}: {col_labels.get(col)}")
            log(f"    value_labels={labels.get(col)}")

# ---------------------------------------------------------------------------
# 2. Compare pandas tiny floats vs pyreadstat for DR1 and DR2
# ---------------------------------------------------------------------------
log("\n" + "=" * 80)
log("SAS TINY FLOAT vs PYREADSTAT")
log("=" * 80)

def is_artifact(s):
    return np.isfinite(s) & (np.abs(s - SAS_ZERO) / SAS_ZERO < 1e-6)

for fname in ["DR1TOT_L.xpt", "DR2TOT_L.xpt"]:
    log(f"\n## {fname}")
    pandas_df = pd.read_sas(RAW / fname, format="xport")
    py_df, _ = pyreadstat.read_xport(str(RAW / fname))
    # align columns
    num_cols = pandas_df.select_dtypes(include=[np.number]).columns
    affected = []
    mismatch_examples = []
    other_tiny = []
    for col in num_cols:
        p = pandas_df[col].to_numpy(dtype=float, na_value=np.nan)
        art = is_artifact(p)
        n_art = int(np.nansum(art))
        # other very small non-zero, non-artifact
        small = np.isfinite(p) & (np.abs(p) > 0) & (np.abs(p) < 1e-10) & ~art
        n_small = int(np.nansum(small))
        if n_small:
            uniq = np.unique(p[small])[:5]
            other_tiny.append((col, n_small, uniq.tolist()))
        if n_art == 0:
            continue
        q = py_df[col].to_numpy(dtype=float, na_value=np.nan)
        art_idx = np.where(art)[0]
        q_vals = q[art_idx]
        n_zero = int(np.sum(q_vals == 0))
        n_nan = int(np.sum(np.isnan(q_vals)))
        n_other = int(len(q_vals) - n_zero - n_nan)
        affected.append((col, n_art, n_zero, n_nan, n_other))
        if n_other:
            mismatch_examples.append((col, np.unique(q_vals[~np.isnan(q_vals) & (q_vals != 0)])[:5]))
    log(f"affected columns: {len(affected)}")
    log(f"{'col':<16} {'pandas_art':>10} {'py_zero':>8} {'py_nan':>8} {'py_other':>8}")
    for row in affected:
        log(f"{row[0]:<16} {row[1]:>10} {row[2]:>8} {row[3]:>8} {row[4]:>8}")
    if mismatch_examples:
        log("MISMATCH EXAMPLES:")
        for m in mismatch_examples:
            log(str(m))
    if other_tiny:
        log("OTHER TINY NON-ARTIFACT VALUES (do not zero):")
        for t in other_tiny[:30]:
            log(str(t))
    # exact equality of truncated constant
    n_exact_trunc = 0
    for col in num_cols:
        p = pandas_df[col].to_numpy(dtype=float, na_value=np.nan)
        n_exact_trunc += int(np.nansum(p == SAS_TRUNC))
    log(f"cells exactly equal to truncated 5.397605e-79: {n_exact_trunc}")

# ---------------------------------------------------------------------------
# 3. Physical activity zeros
# ---------------------------------------------------------------------------
log("\n" + "=" * 80)
log("PHYSICAL ACTIVITY RAW vs CLEANED")
log("=" * 80)

paq_pd = pd.read_sas(RAW / "PAQ_L.xpt", format="xport")
paq_py, paq_meta = pyreadstat.read_xport(str(RAW / "PAQ_L.xpt"))
log("PAQ columns: " + ", ".join(paq_py.columns.tolist()))
log("value labels of interest:")
for col in ["PAD790Q", "PAD790U", "PAD800", "PAD810Q", "PAD810U", "PAD820", "PAD680"]:
    log(f"  {col} label={paq_meta.column_names_to_labels.get(col)}")
    log(f"    values={ (paq_meta.variable_value_labels or {}).get(col) }")

cleaned = pd.read_csv(PROC / "Physical_activity_cleaned.csv")

for col in ["PAD790Q", "PAD800", "PAD810Q", "PAD820", "PAD680"]:
    p = paq_pd[col].to_numpy(dtype=float)
    q = paq_py[col].to_numpy(dtype=float)
    art = is_artifact(p)
    log(f"\n{col}: pandas artifact={int(np.nansum(art))} pyreadstat at those rows: "
        f"zero={int(np.nansum((q==0) & art))} nan={int(np.nansum(np.isnan(q) & art))} "
        f"other={int(np.nansum(art) - np.nansum((q==0)&art) - np.nansum(np.isnan(q)&art))}")
    # value counts of pyreadstat including 0
    s = pd.Series(q)
    vc = s.value_counts(dropna=False).head(8)
    log(f"  pyreadstat top values:\n{vc.to_string()}")
    if col in cleaned.columns:
        c = pd.to_numeric(cleaned[col], errors="coerce")
        log(f"  cleaned: n={len(c)} missing={int(c.isna().sum())} zeros={int((c==0).sum())} min={c.min()}")

# How many artifact zeros were turned into NaN, restricted to adult SEQNs in integrated
train = pd.read_csv(PROC / "Training_dataset.csv", usecols=["SEQN", "PAD790Q", "PAD810Q", "PAD800", "PAD820", "PAD680",
                                                            "Moderate_Activity_Minutes_Weekly", "Vigorous_Activity_Minutes_Weekly",
                                                            "Total_Activity_Minutes_Weekly", "Moderate_Activity_Weekly",
                                                            "Vigorous_Activity_Weekly"])
log("\nTraining PA mins describe:")
log(train[["Moderate_Activity_Minutes_Weekly", "Vigorous_Activity_Minutes_Weekly", "Total_Activity_Minutes_Weekly"]].describe().to_string())
log(f"training zeros moderate mins={(train['Moderate_Activity_Minutes_Weekly']==0).sum()}")
log(f"training zeros vigorous mins={(train['Vigorous_Activity_Minutes_Weekly']==0).sum()}")
log(f"training zeros total mins={(train['Total_Activity_Minutes_Weekly']==0).sum()}")

# Map raw pyreadstat zeros to training SEQN
paq_py["SEQN"] = paq_py["SEQN"].astype(float)
merged = train.merge(paq_py[["SEQN", "PAD790Q", "PAD810Q", "PAD800", "PAD820", "PAD680"]], on="SEQN", suffixes=("_clean", "_raw"))
for col in ["PAD790Q", "PAD810Q", "PAD680"]:
    raw_zero = merged[f"{col}_raw"] == 0
    clean_nan = merged[f"{col}_clean"].isna()
    log(f"TRAIN {col}: raw_zero={int(raw_zero.sum())} of which clean is NaN={int((raw_zero & clean_nan).sum())} clean is 0={int((raw_zero & (merged[f'{col}_clean']==0)).sum())}")

# ---------------------------------------------------------------------------
# 4. Residual codes in training
# ---------------------------------------------------------------------------
log("\n" + "=" * 80)
log("TRAINING VALUE COUNTS FOR NONRESPONSE CANDIDATES")
log("=" * 80)
cols = ["DBQ095Z", "DBD100", "DRQSPREP", "DR1STY", "DR1SKY", "DRQSDIET",
        "DR1_300", "DR1TWSZ", "DRD340", "DRD360", "DR2_300", "DR2TWSZ", "DR2STY", "DR2SKY", "DRD370Q"]
train2 = pd.read_csv(PROC / "Training_dataset.csv", usecols=["SEQN"] + cols)
for col in cols:
    vc = train2[col].value_counts(dropna=False).sort_index()
    log(f"\n{col} unique={train2[col].nunique(dropna=True)} missing={train2[col].isna().sum()}")
    log(vc.to_string())

# ---------------------------------------------------------------------------
# 5. Feature kinds ending with Q that are actually binary fish/shellfish
# ---------------------------------------------------------------------------
log("\n" + "=" * 80)
log("DRD370* / DRD350* UNIQUE COUNTS IN TRAINING")
log("=" * 80)
feat = pd.read_csv(PROC / "Feature_selection_report.csv")
mask = feat["Column_Name"].str.match(r"DRD3(50|70)")
log(feat.loc[mask, ["Column_Name", "Description", "Feature_Kind", "Data_Type", "Unique_Values", "Missing_Percentage", "Consider_for_ML"]].to_string(index=False))

(OUT / "_diag_notes.txt").write_text("\n".join(lines), encoding="utf-8")
log("\nWrote diagnostics.")
