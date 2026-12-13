# Stage 22 - ML Verification Summary

## 1. Scope and method

This report documents a read-only verification of the offline ML component in `ml-recommendation/`. No data, script, model, dependency, or existing report was changed. The saved preprocessing pipeline and K-Means estimator were loaded from disk and used to reproduce the saved matrices, labels, and metrics.

The verification covers:

- Raw NHANES input inventory.
- Corrected dataset and train/test split integrity.
- Feature-selection specification.
- Preprocessing artifact reproducibility.
- K-Means model metadata and cluster-label reproduction.
- Cluster-profile counts and summary values.
- Environment and dependency reproducibility.
- The intentional offline boundary between Python and the Java application.

The Java application does not invoke Python at runtime. The live recommendation path is the rule-based Java engine described in the Stage 20 and Stage 22 final audit reports.

**ML verification result: PASS for the included artifacts, with one non-blocking reproducibility WARNING.**

| Status | Count |
|---|---:|
| PASS | 10 |
| WARNING | 1 |
| FAIL | 0 |
| NOT APPLICABLE | 2 |

## 2. Environment

Verified Python environment: `ml-recommendation/venv`.

| Package | Version |
|---|---|
| Python | 3.14.6 |
| pandas | 3.1.2 |
| NumPy | 2.5.5 |
| scikit-learn | 1.10.0 |
| matplotlib | 3.11.2 |
| joblib | 1.6.0 |
| scipy | 1.18.1 |
| pyreadstat | 1.3.8 |

Verification note: the raw XPT files were read with `pandas.read_sas(..., format="xport", encoding="latin1")` because the installed `pyreadstat` rejected one byte sequence during the read-only audit. This affects only the audit inspection method; the saved project artifacts were already generated successfully.

## 3. Raw data inventory - PASS

All eight expected NHANES XPT files are present and readable.

| Dataset | Rows | Columns |
|---|---:|---:|
| `DEMO_L.xpt` | 11,933 | 27 |
| `BMX_L.xpt` | 8,860 | 22 |
| `DR1TOT_L.xpt` | 8,860 | 168 |
| `DR2TOT_L.xpt` | 8,860 | 85 |
| `PAQ_L.xpt` | 8,153 | 8 |
| `SLQ_L.xpt` | 8,501 | 7 |
| `MCQ_L.xpt` | 11,744 | 35 |
| `DBQ_L.xpt` | 11,933 | 27 |

No required source file is missing.

## 4. Dataset and split integrity - PASS

| Artifact | Rows | Columns |
|---|---:|---:|
| Integrated corrected dataset | 7,809 | 309 |
| Corrected training dataset | 6,247 | 309 |
| Corrected testing dataset | 1,562 | 309 |

Verified:

- No missing `SEQN` in integrated, training, or testing data.
- No duplicate `SEQN` in integrated, training, or testing data.
- Training/testing `SEQN` overlap: 0.
- The union of training and testing participants equals the integrated participant set.
- Training and testing row counts sum to 7,809.
- Training SHA-256: `00fd53edeb6011c4d2292573ffc6a6e1cad61ae94833684167da394f6f7e9481`.
- Testing SHA-256: `bdcf48cc2abe34fd8a5cd4c9852fe9f03d263340dabfc6ac58486c75363181a2`.
- Final selected feature SHA-256: `4fc64c76119638ff636e6f93964cca55927525f9c553d9b3a4f9d63cfc546049`.

Authoritative corrected inputs are:

- `ml-recommendation/data/processed/corrected/Corrected_Training_dataset.csv`
- `ml-recommendation/data/processed/corrected/Corrected_Testing_dataset.csv`

Important: `ml-recommendation/outputs/data_quality_correction/Corrected_*.csv` are Stage 15 preservation snapshots. They are byte-identical to the uncorrected `data/processed/*.csv` files, not to the authoritative corrected files. They should not be used for modelling or reproduction.

## 5. Feature specification - PASS

The selected feature set contains 21 model features. The exact order is recorded in `Final_Selected_Features.csv` and matches the saved preprocessing pipeline and K-Means model.

Verified properties:

- 21 features are present in the saved matrices.
- `SEQN` is excluded from modelling.
- `BMXBMI` is excluded from modelling.
- Numerical features use median imputation and standard scaling.
- Categorical/indicator features use most-frequent imputation and are not scaled.
- Categorical medical indicators contain only `0` and `1`.

## 6. Preprocessing reproducibility - PASS

Verified artifacts:

- `preprocessing_pipeline.joblib`
- `Preprocessed_Training_Data.csv`
- `Preprocessed_Testing_Data.csv`

Checks:

| Check | Result |
|---|---|
| Saved pipeline type | `ColumnTransformer` |
| Model-ready training shape | 6,247 x 21 |
| Model-ready testing shape | 1,562 x 21 |
| Missing values | 0 |
| Non-finite values | 0 |
| Training transform vs saved matrix | Maximum absolute difference `0.0` |
| Testing transform vs saved matrix | Maximum absolute difference `0.0` |
| Saved column order | Matches selected-feature specification |

The saved preprocessing artifact is internally consistent and reproduces the stored matrices exactly.

## 7. K-Means model verification - PASS

Verified artifacts:

- `models/kmeans_model.joblib`
- `models/kmeans_model_metadata.json`
- `outputs/clustering/Training_Cluster_Labels.csv`
- `outputs/clustering/Testing_Cluster_Labels.csv`
- `outputs/clustering/Cluster_Profiles.csv`
- `outputs/clustering/K_Selection_Report.csv`
- `outputs/clustering/Clustering_Report.txt`

Model checks:

| Check | Result |
|---|---|
| Number of clusters | 4 |
| `n_features_in_` | 21 |
| Feature names/order | Match preprocessing and selection artifacts |
| Center matrix shape | 4 x 21 |
| Saved training labels | 6,247 |
| Saved testing labels | 1,562 |
| Reloaded model prediction vs saved labels | 0 mismatches, training and testing |
| Model inertia | `56730.63715480374` |
| Recalculated inertia | `56730.63715480374` |
| Metadata inertia | `56730.63715480374` |
| Silhouette | `0.102524068108162` |
| Metadata silhouette | `0.102524` |

Cluster distributions:

| Cluster | Training count | Training percentage | Testing count |
|---:|---:|---:|---:|
| 0 | 115 | 1.84% | 34 |
| 1 | 2,027 | 32.45% | 531 |
| 2 | 1,336 | 21.39% | 334 |
| 3 | 2,769 | 44.33% | 663 |
| **Total** | **6,247** | **100%** | **1,562** |

Cluster summary from `Cluster_Profiles.csv`:

| Cluster | N | Mean age | Mean BMI | Median BMI | Mean calories | Any selected condition |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 115 | 53.31 | 29.75 | 28.1 | 2,020.53 | 60.87% |
| 1 | 2,027 | 35.80 | 27.51 | 26.4 | 1,805.12 | 31.87% |
| 2 | 1,336 | 51.88 | 33.46 | 31.8 | 2,577.99 | 53.44% |
| 3 | 2,769 | 67.68 | 29.09 | 28.1 | 1,716.41 | 71.94% |

The four profile rows sum to 6,247 participants and match the saved training-label counts.

### Model-quality caveat

The K=4 silhouette score is weak (`0.102524`). The K-selection evidence shows:

| K | Silhouette | Minimum cluster size | Selected |
|---:|---:|---:|---|
| 2 | 0.595155 | 149 | No |
| 3 | 0.159571 | 117 | No |
| 4 | 0.102524 | 115 | Yes |
| 5 | 0.103305 | 43 | No |

K=4 was selected for interpretability and to avoid very small clusters at higher K. The clusters are exploratory population segments, not validated clinical classes or a personalisation model. This limitation is documented and is consistent with the application not claiming live cluster assignment.

## 8. Java-Python integration verification - NOT APPLICABLE

The Java application does not use the Python model at runtime. There is no subprocess call, Python service, or model-file read in the Java runtime.

The Java input form cannot construct a defensible complete 21-feature model row. Stage 20A mapping recorded:

- 1 direct mapping.
- 2 transformable mappings.
- 14 partial mappings.
- 4 unavailable mappings.

The API therefore reports:

- `clusterAssignmentAvailable: false`
- `clusterStatus: "UNAVAILABLE_INCOMPLETE_MODEL_INPUTS"`

This is an intentional, documented safety boundary, not a failure. Runtime ML integration is correctly marked not applicable.

## 9. Reproducibility assessment - WARNING

The saved artifacts are reproducible for inspection and inference in the existing environment. The raw data, corrected data, preprocessing pipeline, model, labels, profiles, and reports are all present.

However, `ml-recommendation/requirements.txt` is not a valid pip requirements file. It contains shell instructions and unpinned package names. The README correctly warns about this and provides direct installation commands, but those commands do not pin versions.

Consequences:

- `pip install -r ml-recommendation/requirements.txt` cannot be used as documented dependency installation.
- A fresh environment may resolve different package versions and change numerical results or serialization compatibility.
- Exact end-to-end retraining from raw XPT files to final model is not guaranteed in a new environment.
- Full retraining was not rerun during this read-only audit.

Minimum corrective action:

- Add a valid pinned `requirements.txt` or generated lock file using the verified environment versions.
- Add a small smoke check that loads the saved pipeline/model and verifies 21 transformed features and a valid cluster output.
- Document that `data/processed/corrected/` is the authoritative modelling input and that Stage 15 `outputs/data_quality_correction/` files are preservation snapshots only.

## 10. Verification result table

| # | Verification item | Status |
|---:|---|---|
| 1 | Raw data inventory | PASS |
| 2 | Corrected dataset integrity | PASS |
| 3 | Train/test split integrity | PASS |
| 4 | Feature-selection specification | PASS |
| 5 | Preprocessing artifact reproduction | PASS |
| 6 | Model artifact load and schema | PASS |
| 7 | Model metadata consistency | PASS |
| 8 | Cluster-label reproduction | PASS |
| 9 | Inertia and silhouette reproduction | PASS |
| 10 | Cluster-profile integrity | PASS |
| 11 | Full pipeline retraining | NOT APPLICABLE - not performed during read-only audit |
| 12 | Java live ML inference | NOT APPLICABLE - intentionally absent |
| 13 | Dependency reproducibility | WARNING - unpinned and invalid manifest |

## 11. Conclusion

The included ML artifacts are complete, internally consistent, and reproducible for read-only verification and inference. The saved pipeline reproduces the saved matrices exactly, the saved model reproduces all labels, and the recorded inertia and silhouette values are accurate.

The ML component is suitable as an offline research and reporting artifact within this project. It is not validated for clinical use, not a strong natural clustering solution, and not connected to live user assignment.

Before presenting the ML work as fully reproducible, replace the invalid/unpinned requirements file with a tested pinned manifest or lock file and add a small artifact smoke check. This is a non-blocking reproducibility warning for the current demonstration, not a failure of the saved model.
