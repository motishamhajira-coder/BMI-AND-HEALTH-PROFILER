# Stage 20 - Rule-Based Personalised Recommendation Engine

## Executive summary

Stage 20 adds a working recommendation engine to the Java/Spring Boot application. The engine turns the inputs the application actually collects into a ranked list of lifestyle recommendations and exposes them through:

```http
POST /api/recommendations/generate
```

The implementation is deliberately rule-based. The saved K-Means model is preserved but is **not** called, because the Java application cannot supply the complete 21-feature input required by the model. The Stage 20A audit found only 1 directly mapped feature, 2 transformable features, 14 partially mapped features, and 4 unavailable features. Guessing, imputing, or forcing a cluster assignment would create unsupported claims, so the endpoint returns:

- `clusterAssignmentAvailable: false`
- `clusterStatus: "UNAVAILABLE_INCOMPLETE_MODEL_INPUTS"`
- a clear `clusterNote` explaining why

The rule engine uses only inputs that are genuinely available: BMI inputs, nutrition inputs, and the optional lifestyle assessment. Safety rules outrank BMI, nutrition, activity, and general guidance. Dietary and allergen constraints filter incompatible food suggestions. Fluid-increasing advice is suppressed when a reported condition may affect fluid balance. The recommendation list is deduplicated, capped at five items, and never allowed to fall below three items.

## 1. Scope and constraints

Implemented in this stage:

- New recommendation enums, catalog model, rule library, engine, request/response DTOs, and controller.
- Optional `calorieIntake` category added to the existing nutrition request for recommendations.
- Frontend payload construction, API client call, state persistence, results panel, renderer, styles, and mock parity.
- Unit and integration tests for rule behavior and endpoint behavior.
- This implementation report.

Preserved without modification:

- The trained K-Means model and metadata under `ml-recommendation/models/`.
- The preprocessing pipeline and Stage 17/18/19 scripts and outputs.
- NHANES source data and cleaned datasets.
- Existing BMI, nutrition, and lifestyle endpoints and their behavior.
- The frontend state key `nutriplate_session_v1`.

Not done in this stage:

- No retraining, refitting, or modification of the ML artifacts.
- No Java-to-Python inference bridge.
- No individual cluster ID is assigned.
- No approximation of the model's missing medical, activity-intensity, or two-day recall features.

## 2. Architecture

```text
Browser
  frontend/js/api.js
    buildRecommendationPayload(...)
        |
        v
POST /api/recommendations/generate
        |
        v
RecommendationController
        |
        v
RecommendationEngine
  - calls BMIService for BMI calculation/classification
  - applies age gate, safety rules, constraint filters, deduplication, ranking
  - reads immutable entries from RecommendationLibrary
        |
        v
RecommendationResponse
  - BMI summary
  - ranked recommendation items
  - cluster availability and limitations
```

Key design choices:

- **Stateless service.** No database, no session, no server-side user state.
- **Immutable catalog.** `RecommendationLibrary` builds an unmodifiable map at startup.
- **Single source of truth for BMI.** The engine calls the existing `BMIService` rather than reimplementing BMI thresholds.
- **Catalog separate from selection logic.** The library describes what can be recommended and why; the engine decides what applies to a given request.
- **Safety is a first-class ranking dimension.** Medical/allergen safety items sort before direct personalisation, general guidance, and contextual reminders.
- **Graceful frontend degradation.** If recommendation generation fails, the existing BMI and nutrition results still render.

## 3. Inputs and model boundary

### 3.1 Request structure

`RecommendationRequest` contains:

| Field | Required | Notes |
|---|---|---|
| `bmi` | Yes | Cascaded validation with the existing `BMIRequest`; age, weight, weight unit, height, and height unit are required. |
| `nutrition` | No | Existing nutrition assessment fields plus the new optional `calorieIntake` category. |
| `lifestyle` | No | Existing lifestyle assessment fields. Not cascaded, so the endpoint can be called before the optional lifestyle flow is complete. |

The `nutrition` and `lifestyle` sections are optional by design. The application shows a recommendation panel after the BMI and nutrition steps, then refreshes it after the lifestyle assessment.

### 3.2 Why no cluster assignment is returned

The model expects 21 features. The mapping from the Stage 20A report is:

| Mapping class | Count | Meaning |
|---|---:|---|
| DIRECT | 1 | Age in years. |
| TRANSFORMABLE | 2 | Weight and height with unit conversion. |
| PARTIAL | 14 | Related but not equivalent inputs, such as activity bands versus intensity-specific minutes. |
| UNAVAILABLE | 4 | No structured Java input exists. |

Examples of the gap:

- Sitting minutes (`PAD680`) are not collected.
- Moderate and vigorous weekly frequencies/durations are not collected separately.
- The form collects broad "heart disease" rather than separate congestive heart failure, coronary heart disease, angina, and heart attack responses.
- Arthritis, stroke, liver disease, and COPD/emphysema/chronic bronchitis have no structured inputs.
- Water, calories, and sleep are collected as bands, not the model's continuous two-day averages.

The engine therefore reports the cluster as unavailable. It still uses the available inputs for transparent rule-based guidance.

### 3.3 BMI and age handling

- Adult BMI categories follow the existing `BMIService` thresholds:
  - `< 18.5`: underweight
  - `18.5 - 24.9`: normal weight
  - `25.0 - 29.9`: overweight
  - `>= 30.0`: obese
- Adult categories are applied only when age is known and at least 20.
- For age under 20, the response sets `adultBmiCategoriesApplied` to `false`, returns `bmi.category = null`, and uses the label `"Not applied"`.
- An explicit age-gate recommendation explains that growth-based assessment is different.
- The BMI section of the recommendation response contains the BMI value, category, and display label.

## 4. Recommendation catalog and priority model

### 4.1 Categories

`RecommendationCategory` provides the category and display label:

- `MEDICAL_SAFETY`
- `BMI_GUIDANCE`
- `NUTRITION`
- `HYDRATION`
- `SLEEP`
- `PHYSICAL_ACTIVITY`
- `RECOVERY`
- `HEALTHY_AGEING`
- `DIETARY_RESTRICTIONS`

### 4.2 Priority tiers

`RecommendationPriority` defines both the tier and its sort rank:

| Priority | Rank | Use |
|---|---:|---|
| `MEDICAL_SAFETY` | 1 | Conditions, allergens, clinical precautions, fluid restrictions, and intensity cautions. |
| `DIRECT` | 2 | Directly triggered by a reported BMI, age, sleep, hydration, calorie, dietary, activity, or recovery input. |
| `GENERAL` | 3 | General healthy-eating, movement, and fallback guidance. |
| `CONTEXTUAL` | 4 | Low-specificity reminders that should not crowd out more relevant advice. |

The catalog contains 46 entries. Each entry records:

- Stable recommendation ID
- Category and display label
- Recommendation text
- Trigger rule description
- Applicable BMI categories or health conditions, where relevant
- Safety compatibility tags
- Priority
- Evidence/source note

### 4.3 Rule sources

The text is general lifestyle and safety guidance. It is not an individual clinical prediction. BMI text is tied to WHO adult screening categories. The engine does not claim that a recommendation was produced by the K-Means model.

## 5. Rule behavior

### 5.1 Medical conditions and safety

The engine reads the selected health conditions and removes the exclusive `NO_KNOWN_HEALTH_CONDITIONS` marker. Each selected condition adds its safety entry:

- Diabetes
- High blood pressure
- Heart disease
- Thyroid disorders
- Asthma
- PCOS
- Other condition

Free-text "other condition" is checked for keywords related to fluid balance:

- kidney, renal, dialysis
- fluid restriction, heart failure
- liver, cirrhosis

If a fluid concern is detected:

- A fluid-restriction safety recommendation is added.
- All hydration recommendations are suppressed.
- No advice to increase water is emitted.
- If a kidney-related term is present, an additional kidney-care recommendation is added.

If a limiting condition is present (heart disease, high blood pressure, asthma, or a fluid concern):

- The engine adds a low-impact activity safety recommendation.
- Strength-training and normal intensity-progression suggestions are suppressed.
- The user is told to avoid sudden intensity increases unless a clinician agrees.

Unselected conditions are not treated as confirmed negatives. For example, the engine does not say "you do not have diabetes" because the form does not collect an explicit per-diagnosis yes/no answer.

### 5.2 Allergens

Each selected food allergy adds an avoidance recommendation:

- Nuts
- Milk
- Eggs
- Soy
- Seafood
- Wheat
- Other allergy, using the free-text value when available

Allergen avoidance entries are safety-priority items. They do not carry compatibility tags that would filter themselves out.

### 5.3 Dietary restrictions

When one or more dietary restrictions are selected, the engine adds a "continue following your restriction(s)" recommendation. The reason lists the selected restrictions.

Food suggestions are filtered by compatibility tags:

- Gluten-free restriction or wheat allergy filters standard balanced-eating guidance and uses the gluten-free variant.
- Dairy-free, lactose-free, or milk allergy filters dairy-tagged items.
- Egg allergy or vegan restriction filters egg-tagged items.
- Soy allergy filters soy-tagged items.
- Nut allergy filters nut-tagged items.
- Seafood allergy, vegetarian, or vegan filters seafood-tagged items.
- Vegetarian or vegan filters animal-tagged items.

For vegetarian, vegan, eggetarian, egg allergy, or seafood allergy, the engine uses plant-protein guidance instead of the omnivore protein suggestion.

### 5.4 BMI and age

For adults, exactly one BMI recommendation is added based on the `BMIService` category. The reason includes the rounded BMI and category label.

For users under 20, no adult BMI category is assigned. The age-gate recommendation is direct priority so it is not crowded out by generic advice.

### 5.5 Sleep

Using the nutrition `SleepDuration` band:

- Less than 5 hours or 5-6 hours: short-sleep guidance.
- 7-8 hours: in-range guidance.
- More than 8 hours: long-sleep guidance.

If `regularSleepSchedule` is explicitly `false`, a consistent-schedule recommendation is added. A missing value is not treated as irregular.

### 5.6 Hydration

If there is no fluid concern:

- Less than 1 litre or 1-2 litres: below-baseline hydration guidance.
- 2-3 litres or more than 3 litres: meets-baseline guidance.
- A contextual hydration-awareness reminder is also available.

The 2-litre value is described as a general screening baseline, not an individual prescription. The engine does not use the BMI service's water requirement as a target for increasing intake.

If a fluid concern is present, all hydration guidance is suppressed as described in section 5.1.

### 5.7 Calories

The recommendation request uses the new `calorieIntake` category from the nutrition form:

- `UNDER_1200` or `C1200_1800`: lower-intake guidance.
- `C2400_3000` or `OVER_3000`: higher-intake guidance.
- `NOT_SURE` or absent: intake-awareness guidance.

`C1800_2400` intentionally has no calorie-specific recommendation; balanced guidance still applies.

The engine uses the category and does not treat the separate `dailyCalories` field as consumed calories. `dailyCalories` is the TDEE returned by the BMI service. The representative values used by the frontend (`1000`, `1500`, `2100`, `2700`, `3250`) are convenience estimates, not measured intake.

### 5.8 Physical activity and recovery

The engine uses the lifestyle fields only when at least one activity detail is present: physical activity level, exercise frequency, or daily steps.

It computes weekly exercise minutes when frequency and average session duration are available:

```text
weekly minutes = exerciseFrequency representative days x average session minutes
```

Low-activity detection:

- Physical activity is sedentary or light, or
- Frequency is never or 1-2 days, or
- Daily steps are below 5,000.

Low activity adds gradual-start guidance. If activity is not low and there is no limiting condition:

- At least 150 weekly minutes adds a meets-guideline recommendation.
- Otherwise a general "maintain and add variety" recommendation is used.

Daily steps below 6,000 add a step-increment recommendation. The text notes that 10,000 steps is illustrative, not a medical target.

Frequency of 5-6 days or daily adds a recovery/rest-day recommendation.

The engine does not derive moderate or vigorous NHANES features from these general activity categories.

### 5.9 Healthy ageing and general fallbacks

Adults aged 65 or older receive strength-and-balance guidance for healthy ageing.

Two general entries are always available:

- Sustainable-habit guidance
- Medical-information disclaimer

### 5.10 Selection, ranking, and conflict handling

The engine builds a `Selection` with these rules:

1. **Deduplicate by stable ID.** An ID can only be added once.
2. **Apply compatibility tags.** Incompatible food items are not added.
3. **Sort by priority rank.** The sort is stable within a rank.
4. **Cap at five items.** Safety items therefore consume the available slots first.
5. **Ensure at least three items.** If fewer than three items are selected, the engine adds fallbacks from hydration awareness, balanced eating, and gradual activity.
6. **Attach a reason to every item.** The frontend displays "Why this" for each recommendation.

This ordering is the main conflict-resolution mechanism. It ensures that safety advice is not displaced by generic healthy-eating or activity advice.

## 6. API contract

### 6.1 Endpoint

```http
POST /api/recommendations/generate
Content-Type: application/json
```

### 6.2 Response shape

```json
{
  "status": "RULE_BASED",
  "clusterAssignmentAvailable": false,
  "clusterStatus": "UNAVAILABLE_INCOMPLETE_MODEL_INPUTS",
  "clusterNote": "A K-Means cluster was not assigned because the 21-feature model needs inputs this application does not collect. The recommendations are rule-based; the cluster profiles were used only as research context when designing the rule library.",
  "adultBmiCategoriesApplied": true,
  "bmi": {
    "value": 26.78,
    "category": "OVERWEIGHT",
    "categoryLabel": "Overweight"
  },
  "recommendations": [
    {
      "id": "BMI_OVERWEIGHT",
      "category": "BMI_GUIDANCE",
      "categoryLabel": "BMI guidance",
      "text": "...",
      "priority": "DIRECT",
      "reason": "Because your adult BMI is 26.78, classified as overweight."
    }
  ],
  "limitations": [
    "K-Means cluster assignment is unavailable because the 21-feature model requires inputs this application does not collect.",
    "Recommendations are general information, not medical advice."
  ]
}
```

### 6.3 Example request

```json
{
  "bmi": {
    "age": 34,
    "weight": 82,
    "weightUnit": "KG",
    "height": 175,
    "heightUnit": "CM"
  },
  "nutrition": {
    "waterIntake": "ONE_TO_TWO_LITRES",
    "calorieIntake": "C1800_2400",
    "dailyCaloriesConsumed": 2100,
    "dailyCalories": 2600,
    "sleepDuration": "SEVEN_TO_EIGHT_HOURS",
    "regularSleepSchedule": true
  },
  "lifestyle": {
    "physicalActivity": "LIGHT",
    "exerciseFrequency": "THREE_TO_FOUR_DAYS",
    "averageExerciseDurationMinutes": 30,
    "exerciseType": "WALKING",
    "dailySteps": 5000,
    "healthConditions": ["NO_KNOWN_HEALTH_CONDITIONS"],
    "otherHealthCondition": null,
    "dietaryRestrictions": ["NO_SPECIFIC_RESTRICTIONS"],
    "otherDietaryRestriction": null,
    "foodAllergies": ["NO_KNOWN_FOOD_ALLERGIES"],
    "otherFoodAllergy": null
  }
}
```

### 6.4 Example response (five selected items)

```json
{
  "status": "RULE_BASED",
  "clusterAssignmentAvailable": false,
  "clusterStatus": "UNAVAILABLE_INCOMPLETE_MODEL_INPUTS",
  "clusterNote": "A K-Means cluster was not assigned because the 21-feature model needs inputs this application does not collect. The recommendations are rule-based; the cluster profiles were used only as research context when designing the rule library.",
  "adultBmiCategoriesApplied": true,
  "bmi": {
    "value": 26.78,
    "category": "OVERWEIGHT",
    "categoryLabel": "Overweight"
  },
  "recommendations": [
    {
      "id": "BMI_OVERWEIGHT",
      "category": "BMI_GUIDANCE",
      "categoryLabel": "BMI guidance",
      "text": "Your BMI is above the adult healthy range. Small, sustainable changes to portions, movement, and sleep can support gradual improvement.",
      "priority": "DIRECT",
      "reason": "Because your adult BMI is 26.78, classified as overweight."
    },
    {
      "id": "SLEEP_IN_RANGE",
      "category": "SLEEP",
      "categoryLabel": "Sleep",
      "text": "Your reported sleep is within the commonly recommended adult range. Keep a consistent schedule to protect it.",
      "priority": "DIRECT",
      "reason": "Because you reported 7-8 hours of sleep."
    },
    {
      "id": "HYDRATION_BELOW_BASELINE",
      "category": "HYDRATION",
      "categoryLabel": "Hydration",
      "text": "Your reported water intake may sit below the general 2-litre screening baseline. Keep water available and sip regularly through the day; needs rise with heat and activity.",
      "priority": "DIRECT",
      "reason": "Because you reported 1-2 litres of water daily, which may be below the general 2-litre screening baseline."
    },
    {
      "id": "PA_GRADUAL_START",
      "category": "PHYSICAL_ACTIVITY",
      "categoryLabel": "Physical activity",
      "text": "Build activity gradually. Short walks or brief movement breaks are a safe start, and consistency matters more than intensity at first.",
      "priority": "DIRECT",
      "reason": "Because your reported activity is limited or infrequent."
    },
    {
      "id": "PA_STEPS",
      "category": "PHYSICAL_ACTIVITY",
      "categoryLabel": "Physical activity",
      "text": "Adding steps in small increments, such as a short walk after meals, can help; 10,000 steps is illustrative, not a medical target.",
      "priority": "DIRECT",
      "reason": "Because your reported daily steps are below 6000."
    }
  ],
  "limitations": [
    "K-Means cluster assignment is unavailable because the 21-feature model requires inputs this application does not collect.",
    "Recommendations are general information, not medical advice."
  ]
}
```

### 6.5 Error behavior

- Missing or invalid BMI data returns HTTP 400 through the existing validation/error handling.
- Missing nutrition or lifestyle data is valid; the engine returns whatever can be supported.
- Recommendation failure on the frontend is non-fatal and does not block BMI or nutrition results.

## 7. Frontend integration

### 7.1 Payload and client

`frontend/js/api.js` now:

- Adds `calorieIntake` to the nutrition payload.
- Adds `buildRecommendationPayload(page1, page2, life, dailyCaloriesEstimate)`.
- Calls the recommendation endpoint after BMI and nutrition in `runHealthAssessment`.
- Adds `generateRecommendations(...)` for refreshing after the lifestyle flow.
- Catches recommendation errors so the assessment still completes.

### 7.2 State and flow

`frontend/js/app.js` now:

- Adds `recommendationResult` to `state.results`.
- Stores the initial recommendation result from the health assessment.
- Refreshes recommendations after the lifestyle submission and merges the lifestyle and recommendation results.
- Keeps the previous recommendations if a refresh fails.

The session remains under `nutriplate_session_v1`. Older saved sessions without `recommendationResult` are handled safely by the renderer.

### 7.3 Rendering

`frontend/index.html` adds a `#recommendations-panel` after the lifestyle summary area, with:

- `#recs-status-badge`
- `#recs-status-note`
- `#recommendation-list`

`frontend/js/results.js` adds:

- Priority display labels (`Safety first`, `Personalised`, `General`, `Context`).
- `renderRecommendations(...)`.
- Rendering of category, priority, recommendation text, and the "Why this" reason.
- Panel hiding when there are no recommendations.

`frontend/css/components.css` adds responsive card/list styles and a print layout.

`frontend/js/mockApi.js` adds a mock recommendation response so mock mode still exercises the panel.

## 8. ML preservation

No ML artifact was changed in this stage:

- `ml-recommendation/models/kmeans_model.joblib`
- `ml-recommendation/models/kmeans_model_metadata.json`
- `ml-recommendation/outputs/preprocessing/`
- `ml-recommendation/outputs/feature_selection/`
- `ml-recommendation/outputs/clustering/`
- `ml-recommendation/src/17_final_feature_selection.py`
- `ml-recommendation/src/18_preprocess_data.py`
- `ml-recommendation/src/19_kmeans_clustering.py`

The cluster profiles were used only as research context while designing the rule library. The Java endpoint does not read the model, does not run preprocessing, and does not return a cluster ID.

## 9. Tests and verification

### 9.1 Automated tests

`RecommendationEngineTest` contains 16 tests covering:

- Default and fallback recommendations
- BMI category selection
- Under-20 BMI age gate
- Short and irregular sleep
- Hydration below/above baseline
- Calorie categories
- Safety-first ordering
- Fluid-concern suppression
- Vegan and nut-allergy filtering
- Gluten-free balanced guidance
- Recovery guidance
- Healthy-ageing guidance
- Missing nutrition data
- Allergen mapping
- All water and sleep combinations
- Deduplication

`RecommendationControllerIntegrationTest` contains 3 tests:

- Successful generation with BMI, nutrition, and lifestyle
- Successful generation without lifestyle
- HTTP 400 when BMI is missing

Verification run:

```text
mvn -q test
```

Result: **84 tests, 0 failures, 0 errors, 0 skipped**. This includes the existing BMI, nutrition, lifestyle, measurement, and controller tests.

Frontend syntax checks:

```text
node --check frontend/js/api.js
node --check frontend/js/app.js
node --check frontend/js/results.js
node --check frontend/js/mockApi.js
```

All passed with exit code 0.

### 9.2 Not covered by automated tests

- No browser end-to-end test or screenshot test was run.
- No production load/performance test was run.
- No clinical review of recommendation wording was performed.

## 10. Limitations and future work

Known limitations:

- Cluster assignment remains unavailable until every model feature can be supplied with defensible semantics. Approximating the missing features would reintroduce the risk Stage 20A identified.
- Recommendation text is general information, not medical advice.
- Free-text condition matching uses simple keyword checks. It can miss unusual wording or synonyms.
- Dietary/allergen filtering is tag-based and intentionally conservative, but it is not a substitute for reading ingredient labels or managing cross-contact risk.
- The hydration baseline is a general screening value, not an individualized fluid prescription.
- The engine caps output at five items. With many safety conditions, safety items can use all slots, leaving general guidance out.
- Calorie categories are band representatives, not measured intake.
- There is no persistence, audit trail, or clinician-facing review workflow.
- The frontend mock is a simplified parity layer, not a full simulation of every backend rule.

Reasonable next steps:

1. Run a browser-based end-to-end check of the BMI -> nutrition -> recommendations -> lifestyle -> refreshed recommendations flow.
2. Add a rule-to-output contract test that snapshots representative request/response pairs.
3. Review recommendation wording with a qualified health professional.
4. Consider collecting the missing model inputs only if there is a clear product reason and a valid measurement design; do not fill them with proxies.
5. If a Python inference service is introduced later, keep the rule-based path as the guaranteed fallback and return cluster IDs only for requests with complete, valid model inputs.

## 11. Files changed

### New Java files

- `src/main/java/com/healthprofiler/enums/CalorieIntakeCategory.java`
- `src/main/java/com/healthprofiler/enums/RecommendationCategory.java`
- `src/main/java/com/healthprofiler/enums/RecommendationPriority.java`
- `src/main/java/com/healthprofiler/model/Recommendation.java`
- `src/main/java/com/healthprofiler/service/RecommendationEngine.java`
- `src/main/java/com/healthprofiler/service/RecommendationIds.java`
- `src/main/java/com/healthprofiler/service/RecommendationLibrary.java`
- `src/main/java/com/healthprofiler/dto/RecommendationRequest.java`
- `src/main/java/com/healthprofiler/dto/RecommendationResponse.java`
- `src/main/java/com/healthprofiler/controller/RecommendationController.java`
- `src/test/java/com/healthprofiler/RecommendationEngineTest.java`
- `src/test/java/com/healthprofiler/RecommendationControllerIntegrationTest.java`

### Modified Java file

- `src/main/java/com/healthprofiler/dto/NutritionAssessmentRequest.java` - added optional `calorieIntake`.

### Modified frontend files

- `frontend/js/api.js`
- `frontend/js/app.js`
- `frontend/js/mockApi.js`
- `frontend/js/results.js`
- `frontend/index.html`
- `frontend/css/components.css`

### Documentation

- `outputs/recommendations/Stage_20_Implementation_Report.md`

### Explicitly unchanged ML artifacts

- `ml-recommendation/models/kmeans_model.joblib`
- `ml-recommendation/models/kmeans_model_metadata.json`
- `ml-recommendation/outputs/preprocessing/`
- `ml-recommendation/outputs/feature_selection/`
- `ml-recommendation/outputs/clustering/`
- `ml-recommendation/src/17_final_feature_selection.py`
- `ml-recommendation/src/18_preprocess_data.py`
- `ml-recommendation/src/19_kmeans_clustering.py`
