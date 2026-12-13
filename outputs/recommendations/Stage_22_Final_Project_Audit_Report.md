# Stage 22 - Final Project Audit Report

## Executive summary

This was a read-only final audit of the Java/Spring Boot application, the NutriPlate frontend, and the offline Python/NHANES machine-learning artifacts. No application source, ML source, dataset, model, dependency, configuration, or existing report was modified. The only files created are the two Stage 22 reports.

**Overall result: GO for demonstration, with non-blocking cleanup warnings.**

There are no failing audit areas. The application build, test suite, API behaviour, browser rendering, session restoration, dataset integrity, preprocessing reproduction, and saved K-Means artifacts were all verified. The remaining issues concern repository hygiene, dependency reproducibility, and documentation portability rather than runtime correctness.

| Status | Count |
|---|---:|
| PASS | 6 |
| WARNING | 3 |
| FAIL | 0 |
| NOT APPLICABLE | 1 |
| **Total audit areas** | **10** |

The application is ready for a final demonstration. The ML component is a verified offline research artifact and is intentionally not used for live user cluster assignment. A fresh environment can run the saved preprocessing/model artifacts, but exact end-to-end retraining is not guaranteed because the Python dependency manifest is not installable or version-pinned.

## 1. Audit scope and constraints

Audited areas:

1. Project structure and repository hygiene.
2. Raw and processed dataset integrity.
3. Preprocessing correctness and artifact preservation.
4. K-Means model, metrics, labels, and cluster profiles.
5. Rule-based recommendation engine.
6. Java-Python integration boundary.
7. Automated tests and prior integration evidence.
8. ML environment and reproducibility.
9. Documentation and discoverability.
10. Final demonstration readiness.

Constraints followed:

- Read-only audit. No fixes were applied.
- Existing Stage 20A, Stage 20, and Stage 21 reports were used as prior evidence.
- The Maven suite was not rerun; the completed Stage 21 surefire evidence was inspected.
- The ML training pipeline was not rerun and generated artifacts were not overwritten.
- The saved preprocessing pipeline and K-Means estimator were loaded read-only to reproduce matrices, labels, and metrics.

Evidence basis:

- Source under `src/main/java/` and `src/test/java/`.
- Frontend under `frontend/`.
- ML code, data, models, and reports under `ml-recommendation/`.
- Existing reports:
  - `outputs/integration_design/Stage_20A_Input_Mapping_Report.md`
  - `outputs/recommendations/Stage_20_Implementation_Report.md`
  - `outputs/recommendations/Stage_21_Integration_Test_Report.md`
- Read-only Python verification using `ml-recommendation/venv`.
- Maven surefire reports under `target/surefire-reports/`.

## 2. Audit result summary

| # | Audit area | Status | Key evidence | Required action |
|---:|---|---|---|---|
| 1 | Project structure and repository hygiene | WARNING | Layered application and complete artifacts exist, but build outputs are tracked and several duplicate/misleading artifacts remain. | Untrack `target/`; clarify or retire the Stage 15 duplicate "Corrected" outputs; remove unreferenced duplicate sprites. |
| 2 | Dataset integrity | PASS | 7,809 integrated rows; 6,247/1,562 split; unique `SEQN`; zero overlap; hashes match. | None. |
| 3 | Preprocessing | PASS | 21 features in exact order; saved pipeline reproduces both matrices with maximum absolute difference `0.0`; no missing or non-finite values. | None. |
| 4 | K-Means model and artifacts | PASS | K=4; 21 features; saved estimator reproduces all train/test labels; inertia and silhouette match metadata exactly. | None for the current research use. Treat clusters as exploratory because separation is weak. |
| 5 | Recommendation engine | PASS | 46-entry catalog; safety-first ordering; allergy/diet filtering; fluid-advice suppression; 3-5 item contract; prior API/browser checks passed. | None. |
| 6 | Java-Python runtime integration | NOT APPLICABLE | No Python process or live inference path exists. Java deliberately does not read the model. The boundary is documented and safe. | None. Do not add runtime inference without complete model inputs. |
| 7 | Testing | PASS | 84 tests across 14 suites; 0 failures/errors/skipped; Stage 21 API checks 7/7 and browser phases 3/3. | None. |
| 8 | ML reproducibility | WARNING | Existing venv runs the saved artifacts; raw data and scripts are present. `requirements.txt` is not pip-installable and packages are unpinned. | Add a valid pinned requirements/lock file and a small artifact smoke test. |
| 9 | Documentation | WARNING | Root README is comprehensive and accurate. Generated ML reports contain machine-specific absolute paths and there is no standalone ML README. | Add an ML README and regenerate reports with relative paths. |
| 10 | Final demonstration readiness | PASS | Spring Boot, frontend, API, session restoration, and fallbacks verified in Stage 21. | Present the rule engine as the live path and the K-Means model as offline research. |

## 3. Detailed audit findings

### 3.1 Project structure and repository hygiene - WARNING

The functional layout is clear and appropriate:

- Java source is separated into controllers, DTOs, enums, services, exceptions, models, and utilities.
- Six test classes cover unit and integration behaviour.
- The frontend is plain HTML/CSS/ES modules with no build step.
- The ML workflow is split into numbered scripts `01` through `19`, with data, models, and outputs separated.

Three non-blocking hygiene problems were found.

#### Finding F-01 - Build output is versioned

Evidence:

- `target/` contains 55 tracked files in `HEAD`.
- The tracked classes do not reflect the current recommendation implementation; for example, the tracked `target/classes` set contains the older BMI classes but not the Stage 20 recommendation classes.
- `HEAD` itself modified tracked files under `target/classes` and `target/surefire-reports`.
- `.gitignore` contains only `/target/`.

Impact:

- Reviewers can see stale compiled classes and test reports that do not represent the current source tree.
- The repository mixes generated build output with source, increasing noise and risk of accidental stale-artifact use.

Minimum corrective action:

- Remove `target/` from Git tracking while preserving local build output, and ignore build/IDE/Python cache directories. This is a Git-cleanup action, not an application-code change.

#### Finding F-02 - Stage 15 "Corrected" copies are ambiguous

Evidence:

- `ml-recommendation/outputs/data_quality_correction/Corrected_Training_dataset.csv` has the same SHA-256 as the uncorrected `ml-recommendation/data/processed/Training_dataset.csv`.
- It does not match the authoritative corrected file at `ml-recommendation/data/processed/corrected/Corrected_Training_dataset.csv`.
- The same pattern applies to the integrated and testing files.
- Stage 15 is a preservation snapshot; Stage 16 is the actual repair stage. The directory and file names do not make that distinction obvious.

Impact:

- A reviewer could select the Stage 15 files believing they are the corrected modelling inputs.
- The Stage 15 report and the Stage 16 report both describe "corrected" outputs in different directories.

Minimum corrective action:

- Rename the Stage 15 artifacts as preservation snapshots, or retire them from the deliverable, and state that `data/processed/corrected/` is the only authoritative modelling input.

#### Finding F-03 - Duplicate unreferenced sprite assets

Evidence:

- `frontend/animation/apple_sprites.webp` is byte-identical to `frontend/assets/animations/apple_sprites.webp`.
- `frontend/animation/salad_sprites.webp` is byte-identical to `frontend/assets/animations/salad_sprites.webp`.
- Runtime references use `assets/animations/`; `frontend/animation/` is not referenced by the frontend or service worker.

Impact:

- Adds approximately 2.7 MB of duplicate tracked media and can confuse future asset edits.

Minimum corrective action:

- Remove the unreferenced `frontend/animation/` copies or document why they must remain.

### 3.2 Dataset integrity - PASS

Verified directly from the raw and processed artifacts:

| Dataset | Rows | Columns |
|---|---:|---:|
| Corrected integrated NHANES | 7,809 | 309 |
| Corrected training | 6,247 | 309 |
| Corrected testing | 1,562 | 309 |

Checks:

- All eight expected raw NHANES XPT files are present: `DEMO_L`, `BMX_L`, `DR1TOT_L`, `DR2TOT_L`, `PAQ_L`, `SLQ_L`, `MCQ_L`, and `DBQ_L`.
- No missing `SEQN` in integrated, training, or testing data.
- No duplicate `SEQN` in integrated, training, or testing data.
- Training/testing `SEQN` overlap: 0.
- Union of training and testing `SEQN` values equals the integrated participant set.
- Corrected training SHA-256 matches the Stage 17/18 recorded hash: `00fd53edeb6011c4d2292573ffc6a6e1cad61ae94833684167da394f6f7e9481`.
- Corrected testing SHA-256 matches the recorded hash: `bdcf48cc2abe34fd8a5cd4c9852fe9f03d263340dabfc6ac58486c75363181a2`.

No integrity defect was found.

### 3.3 Preprocessing - PASS

Evidence from `Preprocessed_Training_Data.csv`, `Preprocessed_Testing_Data.csv`, `preprocessing_pipeline.joblib`, and the corrected source data:

- Exactly 21 model features are present in the expected order.
- `SEQN` and `BMXBMI` are absent from the model matrices.
- Training matrix: 6,247 rows x 21 columns.
- Testing matrix: 1,562 rows x 21 columns.
- Missing values after preprocessing: 0.
- Non-finite values: 0.
- Categorical medical features contain only `0` and `1`.
- The saved `ColumnTransformer` reproduced the saved training and testing matrices from the corrected source rows with maximum absolute difference `0.0` for both splits.

The stored feature-selection specification, preprocessing configuration, matrix column order, and saved pipeline are consistent.

### 3.4 K-Means model and artifacts - PASS

Evidence from `kmeans_model.joblib`, `kmeans_model_metadata.json`, cluster labels, profiles, and preprocessing outputs:

- `K = 4`.
- `n_features_in_ = 21`.
- Model feature order matches the Stage 17/18/19 specification.
- Excluded key columns are `SEQN` and `BMXBMI`.
- Loading the saved estimator and predicting on the saved preprocessed matrices reproduced every saved training and testing label with 0 mismatches.
- Model inertia: `56730.63715480374`.
- Recalculated inertia: `56730.63715480374`.
- Metadata inertia: `56730.63715480374`.
- Silhouette: `0.102524068108162`; metadata records `0.102524`.
- Cluster label counts in training: cluster 0 = 115, cluster 1 = 2,027, cluster 2 = 1,336, cluster 3 = 2,769.
- The four cluster-profile counts sum to 6,247 and match the label counts.

Quality caveat:

- The selected K=4 silhouette (`0.102524`) is weak and is lower than K=2 (`0.595155`) and K=3 (`0.159571`). K=4 was selected for interpretability and to avoid singleton/micro-clusters at higher K. This is documented in the README and Stage 19 report.
- The clusters are exploratory population segments, not diagnoses or validated predictive classes. This limitation is appropriately reflected in the application: no live cluster assignment is claimed.

No artifact integrity failure was found.

### 3.5 Recommendation engine - PASS

Verified structure and prior integration evidence:

- `RecommendationIds` defines 46 unique recommendation identifiers.
- `RecommendationLibrary` registers 46 catalog entries.
- `RecommendationEngine` enforces a maximum of 5 recommendations and a minimum fallback of 3.
- Priority ordering is safety-first: `MEDICAL_SAFETY`, then `DIRECT`, `GENERAL`, and `CONTEXTUAL`.
- Allergy and dietary-restriction tags filter incompatible food guidance.
- A reported fluid-related condition suppresses hydration-increasing advice and normal strength progression; low-impact medical activity guidance remains.
- BMI categories are applied only to adults aged 20 or older.
- The endpoint returns `status: "RULE_BASED"`, `clusterAssignmentAvailable: false`, and `clusterStatus: "UNAVAILABLE_INCOMPLETE_MODEL_INPUTS"`.

Stage 21 evidence confirmed:

- API scenarios A-E passed; validation scenarios F-G returned HTTP 400.
- Medical-safety items appeared first where applicable.
- Nut-allergy filtering removed omnivore protein advice and selected plant protein guidance.
- Fluid-concern suppression removed all `HYDRATION_*` recommendations.
- Incomplete optional data still returned five recommendations without fabricating missing data.
- Browser rendering showed all reasons, the rule-based badge, the cluster note, and the expected safety ordering.

### 3.6 Java-Python runtime integration - NOT APPLICABLE

There is no live Python process, Python HTTP service, JPype bridge, or subprocess model call in the Java application.

This is intentional and consistent with the Stage 20A mapping audit:

- Only 1 of 21 model features is directly mapped.
- 2 are transformable.
- 14 are partial.
- 4 are unavailable.
- The Java form cannot construct a defensible complete 21-feature row.

The Java application therefore does not read the model at runtime and does not assign a cluster. The offline boundary is documented in the README, Stage 20A report, Stage 20 report, and API response. This is not a defect; it is the correct safety decision for the current input set.

### 3.7 Testing - PASS

Inspected Maven evidence:

| Metric | Result |
|---|---:|
| Test suites | 14 |
| Tests | 84 |
| Failures | 0 |
| Errors | 0 |
| Skipped | 0 |

The suite includes BMI calculation/classification, measurement conversion, nutrition/lifestyle assessment, recommendation-engine unit tests, and recommendation-controller integration tests.

Stage 21 additionally recorded:

- API scenarios: 7/7 passed.
- Browser phases: 3/3 passed.
- Browser console errors: 0.
- Browser console warnings: 0.
- Same-origin request failures: 0.
- Runtime exceptions: 0.
- Chart.js loaded during the tested online session.
- Session restoration after refresh passed.
- No horizontal overflow at the tested viewport.

There is no committed frontend unit-test framework or retained browser-test harness. Stage 21 browser verification is documented in the report but not reproducible as a committed script. This is a testing-evidence limitation, not a current functional failure.

### 3.8 ML reproducibility - WARNING

What is reproducible now:

- The `ml-recommendation/venv` environment exists and loads all saved artifacts.
- Verified versions: Python `3.14.6`, pandas `3.1.2`, NumPy `2.5.5`, scikit-learn `1.10.0`, matplotlib `3.11.2`, joblib `1.6.0`, scipy `1.18.1`, pyreadstat `1.3.8`.
- Raw NHANES XPT files, corrected datasets, preprocessing outputs, model, metadata, labels, and reports are all present.
- The saved pipeline and estimator reproduce the saved matrices, labels, inertia, and silhouette.

What is not guaranteed:

- `ml-recommendation/requirements.txt` is not a valid `pip install -r` file. It contains shell instructions and unpinned package names.
- The README correctly warns about this and provides direct installation commands, but those commands are also unpinned.
- A fresh environment may resolve different package versions and produce different numerical results or serialization compatibility.
- The full pipeline was not retrained during this audit, by design, so exact end-to-end regeneration in a clean environment is not certified.

**Determination:** the saved artifacts are reproducible for inspection and inference; full pipeline retraining is only partially reproducible.

Minimum corrective action:

- Add a valid `requirements.txt` with tested versions, or a lock file generated from the working environment.
- Optionally add a small smoke script that loads the saved pipeline/model, transforms a fixture row, and asserts feature count and expected cluster output.

### 3.9 Documentation - WARNING

The root `README.md` is comprehensive and accurate. It covers:

- Project overview and architecture.
- Technology versions and hardware/software requirements.
- Backend, frontend, and ML setup.
- ML stage order and artifact locations.
- API contracts and examples.
- Testing commands and Stage 21 evidence.
- Troubleshooting, including the invalid requirements file and expected cluster unavailability.

Remaining documentation issues:

- Generated Stage 17, 18, and 19 reports contain machine-specific absolute paths such as `C:\Users\lenovo\...`, which reduces portability.
- There is no standalone `ml-recommendation/README.md`; ML usage is documented only in the root README and generated reports.
- The Stage 15/16 "Corrected" naming ambiguity described in Finding F-02 is not explained in the documentation.
- Browser verification evidence exists only as prose in the Stage 21 report; no screenshots, console logs, or response fixtures are retained.

Minimum corrective action:

- Add a concise ML README with inputs, outputs, authoritative data paths, and the requirements limitation.
- Regenerate or annotate reports with relative paths and explicitly identify `data/processed/corrected/` as authoritative.

### 3.10 Final demonstration readiness - PASS

The application is ready to demonstrate:

- Spring Boot 3.2.0 targets Java 17 and builds with Maven 3.9.16.
- The frontend is served by Spring Boot from `file:frontend/`.
- The live recommendation path is the Java rule engine.
- Stage 21 verified the complete BMI, nutrition, lifestyle, recommendation, rendering, and session-restoration flow.
- The API and browser checks found no application errors.

Demonstration caveats:

- The backend was not left running after the audit; port 8080 was free.
- Internet access is recommended for Google Fonts, GSAP, and Chart.js CDN assets. GSAP calls are guarded and Chart.js has a visible offline fallback, but a fully network-isolated demo will lose some visual treatment and interactive charts.
- Do not claim per-user K-Means personalisation. The correct claim is rule-based personalisation with an offline K-Means research component.

## 4. Missing or incomplete artifacts

No required runtime, dataset, preprocessing, or model artifact is missing.

Optional or quality-related items that are absent or weak:

- No valid pinned Python requirements manifest.
- No standalone ML README.
- No committed frontend/browser test harness, screenshots, console logs, or API-response fixtures.
- No browser or API test rerun during Stage 22; Stage 21 evidence was reused.
- Tracked `target/` content is incomplete relative to the current build.

## 5. ML reproducibility conclusion

| Question | Answer |
|---|---|
| Are all raw and processed datasets present? | Yes. |
| Are preprocessing artifacts present and loadable? | Yes. |
| Does the saved preprocessor reproduce the saved matrices? | Yes, with maximum absolute difference `0.0`. |
| Does the saved model reproduce saved labels? | Yes, with 0 mismatches. |
| Are recorded model metrics accurate? | Yes for inertia and rounded silhouette. |
| Can a new environment install dependencies directly from `requirements.txt`? | No. |
| Can full retraining be guaranteed to produce identical results? | Not verified; unpinned dependencies prevent that guarantee. |
| Is the model required for the live application? | No. The Java rule engine is the live path. |

## 6. Recommended final actions

Priority order:

1. **Fix ML dependency reproducibility.** Replace the notes-only `requirements.txt` with a valid pinned manifest or lock file generated from the verified environment. Add a minimal load/transform/predict smoke check.
2. **Clean repository artifacts.** Untrack `target/`, clarify or retire the Stage 15 duplicate "Corrected" files, remove unreferenced duplicate sprites, and expand ignore rules for build, IDE, and Python cache output.
3. **Improve documentation portability.** Add `ml-recommendation/README.md`, regenerate ML reports with relative paths, and state that `data/processed/corrected/` is the authoritative modelling dataset.
4. **Preserve the current runtime boundary.** Keep the Java rule engine as the guaranteed path. Do not add live K-Means assignment unless a complete, defensible 21-feature input can be collected and validated.
5. **For demonstration.** Start the backend from the repository root with `mvn spring-boot:run`, use the documented Stage 21 scenarios, and confirm network access for CDN assets or pre-cache/vendor them if the venue is offline.

## 7. Final verdict

**Application: PASS for demonstration.**

**ML artifact integrity: PASS for the included offline research artifacts.**

**Reproducibility and repository presentation: WARNING, non-blocking.**

No FAIL condition was found. The remaining warnings should be resolved before treating the repository as a fully reproducible, release-quality submission, but they do not prevent the current application from being demonstrated or evaluated.
