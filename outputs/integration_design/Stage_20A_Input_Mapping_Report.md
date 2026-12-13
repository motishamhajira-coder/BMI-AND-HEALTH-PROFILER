# Stage 20A — Input Mapping and Integration Design

## Executive summary

The current Java application cannot reliably supply the 21-feature input required by the saved K-Means model. It has **1 directly mapped feature, 2 transformable features, 14 partially mapped features, and 4 unavailable features**. The weight and height can be normalized to the model's units, but current Java selections do not provide many of the model's required measurements at the required precision or medical specificity.

The saved preprocessing artifact is designed to transform one row without fitting again, and the saved K-Means estimator can predict from that transformed row. This is technically possible only after constructing all 21 feature values in the expected schema and semantics. It does not make the present Java form sufficient. Do not fill the gaps with guesses, category midpoints, unrelated proxies, or missing medical values interpreted as “No.” Keep the Java rule-based recommendations available whenever a complete, defensible model input cannot be obtained.

This was a read-only audit. No Java/Python source, dataset, model, or preprocessing artifact was changed; no integration code was created or run, and no packages were installed.

## 1. Existing Java input inventory

The application has browser forms in `frontend/`, browser-side state/payload builders in `frontend/js/`, and three Spring request DTOs/endpoints. The browser sends the BMI request first; nutrition follows with the TDEE returned by BMI. Lifestyle assessment is a separate, optional flow. The browser persists input state in `sessionStorage`; the Java API is stateless.

| Form/domain | Inputs actually collected | Current representation and validation | Notes relevant to mapping |
|---|---|---|---|
| Body details / BMI | Weight; weight unit (`KG`/`LBS`) | Decimal; browser validates 2–350 kg after unit normalization. Backend `BMIRequest` accepts 0.5–700 in the submitted unit. `BMIService` converts to kg. | Same measured quantity as BMXWT; normalize to kg. |
| Body details / BMI | Height; height unit (`CM`/`FEET`); optional inches when feet selected | Decimal cm, or whole feet plus 0–11.9 inches. Browser validates 50–272 cm. Backend validates the submitted height number and converts it to metres/cm. | Same measured quantity as BMXHT; normalize to cm. |
| Body details / BMI | Age | Whole years; browser 2–120; backend 1–120. | Model training data are NHANES adults (20+); values at/above 80 are represented as 80 in the source data. The application accepts ages below and above this population/range. |
| Optional BMI estimate | Biological sex (`MALE`/`FEMALE`); typical activity level (`SEDENTARY`, `LIGHTLY_ACTIVE`, `MODERATELY_ACTIVE`, `VERY_ACTIVE`, `EXTRA_ACTIVE`) | Optional selections for BMR/TDEE. | Neither is a K-Means feature. TDEE is not calorie intake. |
| Nutrition | Daily water intake: `<1`, `1–2`, `2–3`, `>3` litres | Required category. Nutrition service uses intervals for a general hydration estimate; it does not calculate an exact intake value in grams. | Coarse range, not the model's daily plain-water gram value. |
| Nutrition | Daily calorie intake: `<1200`, `1200–1800`, `1800–2400`, `2400–3000`, `>3000` kcal, or “not sure” | Browser maps choices to `1000`, `1500`, `2100`, `2700`, `3250` kcal, or `null` respectively. DTO's `dailyCaloriesConsumed` is optional and numeric. | The UI's values are bin representatives, not measured 2-day averages. `dailyCalories` is a separate TDEE value from BMI; do not use it as intake. |
| Nutrition | Sleep duration: `<5`, `5–6`, `7–8`, `>8` hours; regular/irregular schedule | Required categorical choices. | Schedule regularity is not a model feature; duration is not collected as continuous hours. |
| Lifestyle / activity | General activity level (`SEDENTARY`, `LIGHT`, `MODERATE`, `ACTIVE`, `VERY_ACTIVE`) | Required category. | Not a measurement of sitting minutes or intensity-specific activity. |
| Lifestyle / activity | Exercise frequency: never, 1–2, 3–4, 5–6 days, daily | Required category. Java enum uses representative days/week values `0`, `1.5`, `3.5`, `5.5`, `7`. | One overall frequency, not separate moderate and vigorous frequencies. |
| Lifestyle / activity | Average exercise session duration | Browser range 0–180 minutes in 5-minute steps; request DTO allows 0–600 minutes. | One duration for selected exercise generally; no duration per intensity. |
| Lifestyle / activity | Exercise type: walking, running, gym, yoga, cycling, sports, other (multi-select) | Other type is optional text. | Activity modality does not establish NHANES moderate/vigorous intensity or provide intensity-specific durations. |
| Lifestyle | Daily steps | Required integer estimate; browser 0–60,000; backend allows 0–100,000. | Not one of the model's 21 features. |
| Medical / lifestyle | Existing conditions: diabetes, high blood pressure, heart disease, thyroid disorders, asthma, PCOS, other; “no known health conditions” is exclusive | Multi-select; selection is required by the lifestyle flow. Optional free text for “other.” | Broad self-reported selection, not one explicit Yes/No response per model diagnosis. Diabetes and high blood pressure are not among the model features. |
| Lifestyle / diet | Dietary restrictions: vegetarian, vegan, eggetarian, gluten-free, lactose-free, dairy-free, other; “no specific restrictions” is exclusive | Multi-select; optional free text for other. | No direct K-Means feature. |
| Lifestyle / diet | Food allergies: nuts, milk, eggs, soy, seafood, wheat, other; “no known food allergies” is exclusive | Multi-select; optional free text for other. | No direct K-Means feature. |

### Validation and data-structure observations

- BMI form-side validation is implemented in `frontend/js/validation.js` and `frontend/js/menuCard.js`; backend validation is on `BMIRequest`. Frontend constraints are narrower/different from the backend DTO constraints.
- Lifestyle browser validation includes the 0–60,000 step range; `LifestyleAssessmentRequest` allows up to 100,000. It requires frequency, duration, type, activity level, a nonempty health-condition set, dietary-restriction set, and allergy set.
- `NutritionAssessmentRequest.dailyCaloriesConsumed` is an optional numeric value, but the live browser form sends a representative value from a category. The separate `dailyCalories` field is the estimated TDEE and must not be mistaken for consumed calories.
- `NO_KNOWN_HEALTH_CONDITIONS` is a global exclusive selection. When another condition is selected, absence of an individual condition from the multi-select is not an explicit “No” answer for that diagnosis.

## 2. Complete 21-feature mapping

Classification describes whether the **actual Java inputs** provide the feature as trained, not whether an approximate or invented value could be produced.

| # | Model feature | Model meaning / expected unit | Corresponding Java input | Class | Mapping assessment |
|---:|---|---|---|---|---|
| 1 | `BMXWT` | Body weight, kg | BMI weight, kg or lb | **TRANSFORMABLE** | Same measurement. Convert pounds to kilograms when needed; frontend/backend already normalize for BMI calculation. |
| 2 | `BMXHT` | Standing height, cm | BMI height, cm or ft + in | **TRANSFORMABLE** | Same measurement. Convert feet/inches to centimetres. |
| 3 | `RIDAGEYR` | Age, years | BMI age | **DIRECT** | Same information and unit for adult ages. The model data are adults and NHANES represents ages at/above 80 as 80; see missing-input analysis for consistent handling. |
| 4 | `Average_Water_Intake_gm` | Mean of available reliable Day 1/Day 2 plain-water recalls, g/day | Water-intake category in litres/day | **PARTIAL** | Related water intake exists, but an interval cannot determine the person's daily grams or the model's two-recall average. It refers to plain water, not necessarily all fluids. |
| 5 | `Average_Calorie_Intake_kcal` | Mean of available reliable Day 1/Day 2 energy recalls, kcal/day | Calorie-intake category; browser sends a representative kcal value or null | **PARTIAL** | Same broad domain/unit, but category representatives lose precision and do not reproduce the model's two-day average recall. |
| 6 | `Average_Sleep_Hours` | Weighted weekday/weekend average sleep, hours/day | Sleep-duration band | **PARTIAL** | Related duration, but a band cannot yield the continuous weighted average. Regularity is a separate Java input and is not part of this feature. |
| 7 | `PAD680` | Typical daily sitting/sedentary minutes, minutes/day | General activity level; exercise frequency/type/duration | **PARTIAL** | Activity-related inputs exist, but none measures daily sitting time. Do not derive sitting from activity level or steps. |
| 8 | `Moderate_Activity_Weekly` | Moderate leisure activity frequency, times/week | Overall exercise-frequency band; activity level; exercise type | **PARTIAL** | Frequency band can provide a rough overall days/week value, but does not isolate moderate activity or identify which sessions qualify. |
| 9 | `Vigorous_Activity_Weekly` | Vigorous leisure activity frequency, times/week | Overall exercise-frequency band; activity level; exercise type | **PARTIAL** | Same limitation as moderate frequency; one overall frequency cannot safely be used for both intensity-specific values. |
| 10 | `Moderate_Activity_Minutes_Weekly` | Moderate leisure activity duration, minutes/week | Overall session-duration slider and overall exercise-frequency band | **PARTIAL** | Multiplying session length by representative frequency would only estimate all activity; intensity and duration per intensity are unavailable. |
| 11 | `Vigorous_Activity_Minutes_Weekly` | Vigorous leisure activity duration, minutes/week | Overall session-duration slider and overall exercise-frequency band | **PARTIAL** | Same limitation as moderate duration; exercise-type labels do not establish vigorous intensity. |
| 12 | `MCQ010` | Ever told the person had asthma; binary | Asthma selection; global “no known health conditions” option | **PARTIAL** | A selected asthma condition can indicate Yes, but the form does not capture an individual Yes/No/Unknown response; unselected asthma with another condition is not a reliable No. |
| 13 | `MCQ160A` | Ever told the person had arthritis; binary | No dedicated arthritis choice; optional “other” text only | **UNAVAILABLE** | No corresponding structured input. Free text cannot be reliably classified as this specific diagnosis. |
| 14 | `MCQ160B` | Ever told the person had congestive heart failure; binary | Broad “heart disease” selection | **PARTIAL** | The broad selection cannot distinguish congestive heart failure from the other cardiac diagnoses in the model. |
| 15 | `MCQ160C` | Ever told the person had coronary heart disease; binary | Broad “heart disease” selection | **PARTIAL** | The broad selection cannot identify coronary heart disease specifically. |
| 16 | `MCQ160D` | Ever told the person had angina; binary | Broad “heart disease” selection | **PARTIAL** | The broad selection cannot identify angina specifically. |
| 17 | `MCQ160E` | Ever told the person had a heart attack; binary | Broad “heart disease” selection | **PARTIAL** | The broad selection cannot establish prior heart attack separately. |
| 18 | `MCQ160F` | Ever told the person had a stroke; binary | No dedicated stroke choice; optional “other” text only | **UNAVAILABLE** | No corresponding structured input. |
| 19 | `MCQ160L` | Ever told the person had a liver condition; binary | No dedicated liver choice; optional “other” text only | **UNAVAILABLE** | No corresponding structured input. |
| 20 | `MCQ160M` | Ever told the person had a thyroid problem; binary | Broad “thyroid disorders” selection | **PARTIAL** | Related input exists, but it does not capture the model's exact “ever told” wording or an explicit response for this individual feature. |
| 21 | `MCQ160P` | Ever told the person had COPD, emphysema, or chronic bronchitis; binary | No dedicated pulmonary diagnosis choice; optional “other” text only | **UNAVAILABLE** | No corresponding structured input. |

**Counts:** DIRECT **1**; TRANSFORMABLE **2**; PARTIAL **14**; UNAVAILABLE **4** (21 total).

## 3. Unit conversions and semantic alignment

1. **Weight:** Model expects kg. For pounds, use `kg = lb × 0.45359237` (equivalently divide by approximately 2.20462262). The BMI service already converts weight to kg.
2. **Height:** Model expects cm. For feet and inches, use `cm = (feet × 12 + inches) × 2.54`; cm input needs no conversion. The BMI service converts height to metres internally and has the equivalent centimetre value available.
3. **Age:** Years are already compatible. No unit conversion is required, but the supported population/range is narrower than the form's accepted range.
4. **Water:** Model value is grams/day. For an exact volume of plain water, approximately 1 litre is 1,000 ml and about 1,000 g at ordinary conditions. This does not turn the form's open-ended/coarse litre bands into exact daily grams or create a two-day average. The current service only interprets ranges for hydration advice.
5. **Calories:** Both domains use kcal/day; no physical unit conversion is required. Browser representative values (`1000`, `1500`, `2100`, `2700`, `3250`) are lossy estimates, and “not sure” is null. Do not substitute TDEE (`dailyCalories`) for consumed intake.
6. **Sleep:** Both use hours, but the model expects a continuous weekly average computed as `(5 × weekday hours + 2 × weekend hours) / 7`; the form only collects duration bands. There is no valid conversion from a band to that average.
7. **Activity:** Model frequencies are intensity-specific times/week and durations are intensity-specific minutes/week. The Java session duration is minutes/session and its frequency is a coarse all-exercise category. The product of these can at most estimate overall weekly time; it cannot assign minutes or days to moderate versus vigorous exercise. `PAD680` is minutes sitting per typical day and has no corresponding Java field.
8. **Medical encoding:** Stage 18 prepares medical values as `"Yes"`/`"No"` before the saved pipeline; the fitted encoder maps `"No"` to 0 and `"Yes"` to 1 without scaling. Raw numeric NHANES codes are first validated as 1/2 and mapped to those strings. Java inputs must provide explicit, feature-specific responses before this encoding; a missing answer must not be converted to `"No"`.

## 4. Medical feature mapping analysis

The model's 10 medical columns are self-reported NHANES “ever told/diagnosed” indicators. They are not current severity, treatment status, or a broad health-risk count. Java currently collects a nonempty, multi-select list with `DIABETES`, `HIGH_BLOOD_PRESSURE`, `HEART_DISEASE`, `THYROID_DISORDERS`, `ASTHMA`, `PCOS`, `OTHER`, or `NO_KNOWN_HEALTH_CONDITIONS`.

- **Partial, conditionally useful:** asthma (`MCQ010`) and thyroid disorder (`MCQ160M`) have related Java choices. The Java choices can communicate a selected positive, but the form does not collect an explicit Yes/No/Unknown response for each model feature.
- **Partial, insufficiently specific:** `MCQ160B`–`MCQ160E` are four separate heart diagnoses. A single `HEART_DISEASE` selection cannot identify which one(s) apply or set the others to No.
- **Unavailable as structured inputs:** arthritis (`MCQ160A`), stroke (`MCQ160F`), liver condition (`MCQ160L`), and COPD/emphysema/chronic bronchitis (`MCQ160P`). The free-text “other” field cannot reliably fill these columns.
- Diabetes and high blood pressure are collected by Java but are **not** columns in this model's 21-feature matrix. They must not be mapped into an unrelated medical column.
- The UI's global “no known health conditions” choice is not a per-condition response contract. In particular, do not treat an unselected diagnosis as No when another condition is selected.
- The fitted pipeline's most-frequent imputation value for every medical feature is No. Passing unknown medical inputs as missing would therefore produce encoded zeros after preprocessing. Although this is what Stage 18's statistical imputer does for dataset missingness, it is not an acceptable substitute for a user's explicit medical answer under this integration's safety/preservation rules.

## 5. Missing-input and applicability analysis

### Inputs the current Java application cannot reliably supply

- Exact daily plain-water grams and the trained 2-day recall average.
- The trained 2-day kcal recall average; the browser provides only coarse bins and a representative value.
- Continuous average sleep hours.
- Daily sitting minutes.
- Separate moderate and vigorous activity frequency and minutes/week.
- Four of the ten exact medical diagnoses; six additional medical columns are at best partial because of broad categories or absent explicit per-feature responses.

That is **14 partial plus 4 unavailable model features**. A mechanical prediction could be forced by approximating or imputing these values, but would not be a reliable prediction from actual Java inputs.

### Population and data-quality constraints

- Training and testing data are described as NHANES **adults**. The selected-feature report notes that `RIDAGEYR` values at/above 80 are represented as 80. The Java form accepts ages 2–120, so ages below 20 are outside the training population. For ages at/above 80, either reproduce the documented source top-code (80) as an explicit feature-definition rule or route to the rule-based path; do not silently clamp without deciding that this source convention applies to user input.
- Stage 17 reports dietary features missing for 38.31% of training records; Stage 18 handles dataset missingness by fitted imputation. This does not recover an individual's true intake.
- The Stage 19 K-Means report gives K=4 a silhouette score of 0.1025, indicating weak separation/overlap in this feature space. Cluster labels are unsupervised segments, not diagnoses or validated outcome probabilities. Recommendations must be presented cautiously and remain subordinate to rules/clinical safety constraints.
- `BMXBMI` is deliberately excluded from the feature matrix and retained separately for rule-based recommendations. `SEQN` is an NHANES participant key, not a user feature, and Java does not collect it.
- The model does not include daily steps, exercise modality, dietary restrictions, or food allergies. These existing Java inputs should remain available to rules and must not be used as substitute model columns.

## 6. Stage 17–19 outputs and saved artifacts

### Stage 17 feature selection

`Final_Selected_Features.csv` and `Final_Feature_Selection_Report.txt` specify the same 21 columns listed in this report. Dietary model features are engineered as means of available reliable recalls: plain water from `DR1_320Z`/`DR2_320Z`, and calories from `DR1TKCAL`/`DR2TKCAL`. Sleep is the weighted weekday/weekend average. The selected medical variables are asthma (`MCQ010`) and nine specific `MCQ160*` diagnoses. Stage 17 explicitly excludes `BMXBMI` and `SEQN`.

### Stage 18 preprocessing

The available fitted artifact is `ml-recommendation/outputs/preprocessing/preprocessing_pipeline.joblib`. Its report and source define:

- Numerical inputs (11): median imputation, then `StandardScaler`, both fit on training data only.
- Categorical medical inputs (10): most-frequent imputation, then binary encoding (`No` → 0, `Yes` → 1), unscaled.
- Derived water/calorie features are prepared before the `ColumnTransformer`; the pipeline itself is not a raw Java-form adapter.
- Preprocessing summary and report contain fitted training statistics; numerical medians/means/scales are listed below. All ten medical mode values are No.

| Numerical feature | Training median (imputation) | Scaler mean | Scaler scale |
|---|---:|---:|---:|
| `BMXWT` | 79.8 | 82.4873 | 19.7655 |
| `BMXHT` | 166.35 | 166.6988 | 8.7880 |
| `RIDAGEYR` | 57.0 | 53.6895 | 17.4839 |
| `Average_Water_Intake_gm` | 1080.0 | 1204.0295 | 907.9430 |
| `Average_Calorie_Intake_kcal` | 1876.0 | 1947.9614 | 648.4319 |
| `Average_Sleep_Hours` | 8.0 | 7.8768 | 1.4911 |
| `PAD680` | 300.0 | 362.8098 | 211.1463 |
| `Moderate_Activity_Weekly` | 3.0 | 3.6890 | 6.0952 |
| `Vigorous_Activity_Weekly` | 0.0 | 1.2244 | 4.1819 |
| `Moderate_Activity_Minutes_Weekly` | 120.0 | 221.3425 | 418.9435 |
| `Vigorous_Activity_Minutes_Weekly` | 0.0 | 71.5055 | 242.3709 |

### Stage 19 model

The saved model `ml-recommendation/models/kmeans_model.joblib` is a separate K-Means estimator, trained with K=4, `random_state=42`, and `n_init=20`. Its metadata lists all 21 feature names, records 6,247 training and 1,562 testing rows, and explicitly lists `SEQN` and `BMXBMI` as excluded columns. Stage 19's report/source documents that the preprocessor transforms raw prepared rows, the estimator is fit on the preprocessed training matrix, and the saved estimator is used with `.predict()` for test rows. The model and preprocessor are separate artifacts, not one end-to-end serialized pipeline.

## 7. Saved preprocessing pipeline: single-row compatibility

**Technical determination: yes, conditionally.** The Stage 18 `ColumnTransformer` can transform a one-row pandas DataFrame using the existing fitted imputers, encoder, and scaler; it does not need `fit`/refit for inference. The corresponding saved K-Means estimator can then predict from the transformed 21-column row. This preserves the fitted transformations and estimator.

The row must be prepared to match the Stage 18 contract:

1. Supply all 21 named model features in the expected feature schema/order.
2. Supply numerical columns in the model's trained units and semantics. In particular, construct the two average dietary features before preprocessing.
3. Supply the ten medical columns as the categories `"Yes"`/`"No"` (or a deliberate missing value only where an explicit, approved missing-data policy permits it). The saved encoder should not be given raw NHANES 1/2 codes or Java's broad condition labels.
4. Call the fitted preprocessor's `transform`, then the saved model's `predict`. Do not call `fit` or `fit_transform`, and do not change/recreate scaler, imputer, encoder, model, or feature order.
5. Keep `BMXBMI` outside the matrix and pass BMI separately to existing rules; do not add `SEQN`.

The artifacts and reports exist, and source/report evidence supports this compatibility determination. This audit did not deserialize or execute the artifacts, so runtime/library-version compatibility was not tested. No package or environment changes are recommended as part of this inspection.

**Current-app determination: no.** The Java form does not supply the required row semantics and cannot provide 14 features beyond partial approximations or 4 features at all. The artifact's ability to transform a row does not make those approximations valid. Do not use the fitted imputer to conceal missing Java inputs, especially unknown medical responses.

## 8. Recommended changes before any implementation

To keep the existing model and preprocessing intact, first make Java data capture match the trained feature contract (or explicitly decide that a differently defined feature requires a future model/data change, outside this stage):

1. Collect exact numeric daily plain-water intake in grams or an equivalent precise volume, and clarify the period/averaging rule; do not use the present litre bands as exact input.
2. Collect numeric daily calorie intake in kcal with a period that approximates the trained two-recall average; do not send a category midpoint or TDEE.
3. Collect continuous sleep hours with a weekday/weekend basis, or a direct weekly average matching the feature definition.
4. Collect typical daily sitting minutes and separate moderate/vigorous frequency per week and minutes per week. Keep step count and activity modality as separate rule inputs.
5. Collect explicit per-diagnosis Yes/No/Unknown responses using the model's diagnosis definitions, including arthritis, CHF, coronary heart disease, angina, heart attack, stroke, liver condition, asthma, thyroid problem, and COPD/emphysema/chronic bronchitis. Unknown must remain unknown; do not interpret a skipped checkbox or free text as No.
6. Gate ML applicability to the training population (adults 20+). For ages at/above 80, apply the documented source top-code to 80 only if that rule is explicitly adopted for user inputs; otherwise route them to rules rather than silently clamping.
7. Keep the current weight/height conversion and BMI calculation; preserve BMI only for rule-based logic. Do not add BMI or any identifier to the ML feature matrix.

## 9. Recommended integration architecture

Keep the Java app and model contract simple and explicit:

1. **Java input/domain layer:** retain the current Java BMI, nutrition, and lifestyle logic as the authoritative rule-based path. After required fields are added, validate each explicit value and applicability range. Keep BMI separate from the model feature DTO.
2. **Inference boundary:** expose a small Python inference service (or equivalent isolated Python process) that loads the existing `preprocessing_pipeline.joblib` and `kmeans_model.joblib` once. Accept typed, named raw-domain fields—not an arbitrary matrix—and construct the exact Stage 18 raw feature frame without fitting.
3. **Python prediction path:** validate completeness and types; derive only features with an approved, definition-preserving derivation; transform with the saved preprocessor; predict with the saved K-Means model. Preserve the 21-feature order and exclude `BMXBMI`/`SEQN`.
4. **Missingness/applicability gate:** if required exact values are unavailable, medical answers are unknown, inputs are outside the supported age/data domain, or validation fails, return an explicit “ML unavailable” result. Do not substitute unrelated Java inputs or use mode/median imputation as a default-user profile.
5. **Recommendation composition:** let Java continue to provide BMI-/rule-based recommendations in every case. Use ML cluster information only as an optional supplemental segment when the gate passes; do not interpret cluster IDs as diagnoses. Preserve domain safety rules (including Java's health-condition precautions), and make fallback/result status visible to the caller.

This separates model-specific transformations from Java business rules, avoids refitting or altering saved artifacts, and gives a clean fallback when the form cannot support a defensible K-Means prediction.

## 10. Audited sources

- [Java request DTOs and services](../../src/main/java/com/healthprofiler/)
- [Frontend form and state/payload builders](../../frontend/)
- [Stage 17 feature-selection source and outputs](../../ml-recommendation/src/17_final_feature_selection.py)
- [Stage 18 preprocessing source and outputs](../../ml-recommendation/src/18_preprocess_data.py)
- [Stage 19 clustering source and outputs](../../ml-recommendation/src/19_kmeans_clustering.py)
- [Saved model and metadata](../../ml-recommendation/models/)
- [Saved preprocessing artifacts and reports](../../ml-recommendation/outputs/preprocessing/)
