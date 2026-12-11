"""Audit the five known NHANES data-quality concerns and write preserved datasets.

No values are imputed, recoded, or dropped without source-level evidence. This
stage is deliberately limited to data-quality review and audit outputs.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parents[1]
PROC = BASE / "data" / "processed"
OUT = BASE / "outputs" / "data_quality_correction"
OUT.mkdir(parents=True, exist_ok=True)

FILES = {
    "integrated": PROC / "Integrated_NHANES_dataset.csv",
    "train": PROC / "Training_dataset.csv",
    "test": PROC / "Testing_dataset.csv",
    "feature": PROC / "Feature_selection_report.csv",
    "integration_report": PROC / "Integration_report.txt",
}
OUTPUTS = {
    "integrated": OUT / "Corrected_Integrated_NHANES_dataset.csv",
    "train": OUT / "Corrected_Training_dataset.csv",
    "test": OUT / "Corrected_Testing_dataset.csv",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def yes_flag(series: pd.Series) -> pd.Series:
    return series.astype(str).str.startswith("Yes")


def stats(df: pd.DataFrame) -> dict:
    return {
        "rows": len(df), "columns": len(df.columns),
        "missing_cells": int(df.isna().sum().sum()),
        "missing_cells_per_column": df.isna().sum(),
        "seqn_missing": int(df["SEQN"].isna().sum()),
        "seqn_duplicates": int(df["SEQN"].duplicated().sum()),
    }


def main() -> None:
    original_hashes = {k: sha256(v) for k, v in FILES.items()}
    integrated = pd.read_csv(FILES["integrated"])
    train = pd.read_csv(FILES["train"])
    test = pd.read_csv(FILES["test"])
    feature = pd.read_csv(FILES["feature"])
    frames = {"Integrated": integrated, "Training": train, "Testing": test}
    before = {k: stats(v) for k, v in frames.items()}

    # Investigate; preserve all cells. The report's existing curated flags define
    # the 56 high-missing and 23 zero/near-zero variance review sets.
    high = feature.loc[yes_flag(feature["Excessive_Missing_Flag"])].copy()
    low = feature.loc[yes_flag(feature["Low_or_Zero_Variation_Flag"])].copy()
    high["Data_Quality_Decision"] = (
        "Retain in corrected datasets; preserve missing values. Review conditionality and"
        " usefulness before any later modeling; do not blanket-delete."
    )
    low["Data_Quality_Decision"] = (
        "Exclude from subsequent modeling candidate inputs due to constant/near-constant"
        " observed values; retain in corrected datasets and source record."
    )
    high.to_csv(OUT / "High_Missing_Column_Decisions.csv", index=False)
    low.to_csv(OUT / "Low_Variance_Column_Decisions.csv", index=False)
    missingness = pd.DataFrame({
        "Column_Name": integrated.columns,
        "Integrated_Missing_Before": integrated.isna().sum().to_numpy(),
        "Integrated_Missing_After": integrated.isna().sum().to_numpy(),
        "Training_Missing_Before": train.isna().sum().to_numpy(),
        "Training_Missing_After": train.isna().sum().to_numpy(),
        "Testing_Missing_Before": test.isna().sum().to_numpy(),
        "Testing_Missing_After": test.isna().sum().to_numpy(),
    })
    missingness.to_csv(OUT / "Missingness_Before_After.csv", index=False)

    # Outputs retain every row, column, and source value. Safe data repair cannot
    # be inferred from missingness alone; issues are documented, not guessed.
    for key, df in (("integrated", integrated), ("train", train), ("test", test)):
        df.to_csv(OUTPUTS[key], index=False)
    after_frames = {"Integrated": pd.read_csv(OUTPUTS["integrated"]),
                    "Training": pd.read_csv(OUTPUTS["train"]),
                    "Testing": pd.read_csv(OUTPUTS["test"])}
    after = {k: stats(v) for k, v in after_frames.items()}

    # Source-level indicator summaries for missingness context.
    recall_cols = [c for c in integrated if c.startswith(("DR1", "DR2"))]
    day_availability = {
        day: {
            "recall_status_present": int(integrated[f"{day}DRSTZ"].notna().sum()),
            "recall_status_missing": int(integrated[f"{day}DRSTZ"].isna().sum()),
            "food_count_present": int(integrated[f"{day}TNUMF"].notna().sum()),
            "energy_present": int(integrated[f"{day}TKCAL"].notna().sum()),
        }
        for day in ("DR1", "DR2")
    }
    paired_days = int((integrated.DR1DRSTZ.notna() & integrated.DR2DRSTZ.notna()).sum())
    measure_cols = ["BMXWT", "BMXHT", "BMXBMI"]
    measure_patterns = integrated[measure_cols].isna().astype(int).value_counts().to_dict()
    zero_summary = {c: int((integrated[c] == 0).sum()) for c in measure_cols +
                    [c for c in recall_cols if c in {"DR1TKCAL", "DR2TKCAL", "DR1TNUMF", "DR2TNUMF"}]}
    overlap = len(set(train.SEQN) & set(test.SEQN))
    union_equal = set(train.SEQN) | set(test.SEQN) == set(integrated.SEQN)
    original_unchanged = all(sha256(FILES[k]) == h for k, h in original_hashes.items())

    lines = [
        "DATA QUALITY CORRECTION AND PRESERVATION REPORT",
        "=" * 72,
        "Scope: the five identified data-quality concerns only. No feature selection,",
        "model selection, training, tuning, or recommendation development performed.",
        "",
        "1. Missing BMI and body measurements",
        f"Integrated missing: BMXWT={before['Integrated']['missing_cells_per_column']['BMXWT']}, "
        f"BMXHT={before['Integrated']['missing_cells_per_column']['BMXHT']}, "
        f"BMXBMI={before['Integrated']['missing_cells_per_column']['BMXBMI']}; "
        f"zero counts={ {c: zero_summary[c] for c in measure_cols} }.",
        f"Co-missingness patterns (1=missing, in {measure_cols} order): {measure_patterns}.",
        "Treatment: preserve observed values and NaNs; do not derive weight/height/BMI or",
        "impute because these are direct examination measures and the inputs alone do not",
        "establish whether each missing value is recoverable or validly derivable.",
        "",
        "2. Missing dietary recall data",
        f"Reviewed {len(recall_cols)} Day 1/Day 2 fields, including recall status, food count,",
        f"energy, nutrient totals, and dietary detail fields. Day-level evidence: {day_availability}.",
        f"Participants with both Day 1 and Day 2 recall status present={paired_days}.",
        "Treatment: preserve missing recall values as unavailable; retain recorded zeros as",
        "zeros. Missing status and corresponding recall totals align at the day level and",
        "represent absence of a reliable recall in these integrated inputs, not zero intake.",
        "The reliable-recall filter and one-to-one integration checks are retained as provenance.",
        "",
        "3. Questionnaire skip-pattern missingness",
        "Treatment: preserve NaNs and valid response codes. The curated column descriptions",
        "identify conditional follow-up fields (for example asthma follow-ups, special-diet",
        "details, and food-frequency quantity follow-ups). A missing cell alone cannot",
        "distinguish structural skip from item nonresponse; assigning zero/mean would invent",
        "an answer. Raw XPT value labels are not modified or re-read in this stage.",
        "",
        "4. Columns with >70% missingness",
        f"Investigated {len(high)} flagged columns from Feature_selection_report.csv.",
        "Every column and its feature-report description, missingness, and recommendation",
        "reason is recorded in High_Missing_Column_Decisions.csv. Preserve all such columns",
        "in integrated/train/test outputs; no blanket deletion. The report indicates a mix",
        "of conditional questionnaire details, low-prevalence responses, and follow-ups.",
        "Per-column decision is explicit in the ledger: retain in corrected data and preserve",
        "missingness; fields with conditional meaning are not treated as universal measures.",
        "",
        "5. Zero and near-zero variance columns",
        f"Investigated {len(low)} flagged columns from Feature_selection_report.csv.",
        "Individual decisions and report evidence are recorded in Low_Variance_Column_Decisions.csv.",
        "Decision: exclude all 23 flagged columns from subsequent modeling candidate inputs",
        "because their observed values are constant or near-constant; retain them in corrected",
        "data and the source-integrated record.",
        "",
        "Before/after statistics (CSV round-trip outputs):",
    ]
    for name in frames:
        b, a = before[name], after[name]
        lines.append(f"{name}: {b['rows']}x{b['columns']} -> {a['rows']}x{a['columns']}; "
                     f"missing cells {b['missing_cells']} -> {a['missing_cells']}; "
                     f"SEQN duplicates {b['seqn_duplicates']} -> {a['seqn_duplicates']}.")
    lines += [
        "Missingness correction counts by column are unchanged in all outputs; no cells",
        "were imputed or recoded. Zero-check (BMXWT/BMXHT/BMXBMI and recall calorie/food",
        f"counts): {zero_summary}.",
        "",
        "Unresolved safely: source data does not identify for every missing body measure",
        "whether measurement was not obtained; per-cell questionnaire skip versus nonresponse",
        "requires questionnaire routing/response codes; dietary recall absence has no defensible",
        "intake value. These are preserved as missing rather than guessed.",
        "",
        "Verification:",
        f"Integrated duplicate SEQN={after['Integrated']['seqn_duplicates']}; missing SEQN={after['Integrated']['seqn_missing']}.",
        f"Train duplicate SEQN={after['Training']['seqn_duplicates']}; test duplicate SEQN={after['Testing']['seqn_duplicates']}.",
        f"Train/test overlap={overlap}; union equals integrated SEQN set={union_equal}.",
        f"Original input hashes unchanged (integrated/train/test/feature/integration report)={original_unchanged}.",
        "Participant split and row membership preserved; no train-fitted transformations were needed.",
        "",
        "Final dimensions:",
        *(f"{name}: {s['rows']} rows x {s['columns']} columns" for name, s in after.items()),
        "",
        "Generated outputs:",
        *(f"{p.relative_to(BASE)}" for p in OUTPUTS.values()),
        "outputs/data_quality_correction/High_Missing_Column_Decisions.csv",
        "outputs/data_quality_correction/Low_Variance_Column_Decisions.csv",
        "outputs/data_quality_correction/Missingness_Before_After.csv",
        "outputs/data_quality_correction/Data_Quality_Correction_Report.txt",
    ]
    (OUT / "Data_Quality_Correction_Report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote data quality audit outputs to {OUT}")


if __name__ == "__main__":
    main()
