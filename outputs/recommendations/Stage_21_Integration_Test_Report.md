# Stage 21 - End-to-End Integration Test Report

## Executive summary

Stage 21 verified the integrated BMI, nutrition, lifestyle, and recommendation flow against the running Spring Boot application and the NutriPlate frontend.

- **API scenarios A-E: PASS.**
- **Validation and regression checks: PASS.**
- **Browser rendering and session-restoration checks: PASS.**
- **Backend log check: PASS**, with no application `ERROR`, `Exception`, or request failures.
- **Existing test suite: PASS**, 84 tests, 0 failures, 0 errors.
- **No application source changes were required during Stage 21.**

The recommendation engine returned three to five ranked items in every valid journey. Medical-safety items were ordered first, dietary and allergen constraints filtered incompatible food advice, and fluid-increasing guidance was withheld when a reported condition could affect fluid balance. The frontend rendered all returned recommendations with reasons, showed the rule-based status correctly, and restored the results screen after a real page refresh from `sessionStorage`.

## 1. Test environment

| Item | Verified value |
|---|---|
| Date | 2026-12-13 |
| Operating system | Windows 10 Pro, version 10.0.19045 |
| Backend | Spring Boot 3.2.0, embedded Tomcat 10.1.16 |
| Server URL | `http://localhost:8080` |
| Build tool | Apache Maven 3.9.16 |
| Runtime JVM | Eclipse Temurin OpenJDK 26.0.2 |
| Java target | 17 |
| Database | None; in-memory request processing |
| Browser | Headless Chrome 158.0.8127.108 |
| Browser viewport | 1418 x 1102 |
| Backend readiness | HTTP 200, frontend HTML served successfully |
| Backend log | No application errors or exceptions |

The application was started from the project root with `mvn spring-boot:run` so that `file:frontend/` was served by Spring Boot.

## 2. Scope and constraints

Verified in this stage:

- BMI assessment, nutrition assessment, and optional lifestyle assessment.
- Initial recommendation generation after BMI and nutrition.
- Updated recommendation generation after lifestyle completion.
- Safety-first ordering and reason text.
- Food-allergy and dietary-restriction filtering.
- Hydration suppression for a reported fluid-related condition.
- Behaviour with incomplete optional assessment data.
- Existing endpoint validation and regression behaviour.
- Frontend rendering, recommendation reasons, chart loading, and responsive overflow.
- Browser page refresh and `nutriplate_session_v1` session restoration.
- Browser console, runtime, network, and backend log checks.

Not changed or re-tested as new work:

- The trained K-Means model and metadata under `ml-recommendation/models/`.
- The preprocessing pipeline, datasets, and Stage 17-19 outputs.
- The Stage 20 recommendation catalog and engine logic, except for integration testing.
- No K-Means cluster assignment was introduced.

## 3. Test approach

### 3.1 API testing

Each scenario was submitted to the live backend with `Invoke-RestMethod` JSON requests. The test checked HTTP success, BMI classification where applicable, recommendation IDs, recommendation ordering, filtering, suppression, and response metadata.

The recommendation endpoint was exercised twice for the relevant scenarios:

1. Before lifestyle data was available.
2. After lifestyle data was supplied.

This verifies the actual two-stage frontend flow rather than only testing one final payload.

### 3.2 Browser testing

The browser test used the live frontend at `http://localhost:8080/#results` and seeded `sessionStorage` with real API responses for deterministic rendering checks. The test then:

- Verified the results screen, BMI display, recommendation panel, five recommendation items, and five `Why this:` reason lines.
- Verified the rule-based badge and the cluster-unavailability explanation.
- Verified that safety-first recommendations appear first for the fluid-concern scenario.
- Removed the seeding script and reloaded the page to confirm true session restoration from existing `sessionStorage`.
- Captured browser console errors, runtime exceptions, failed same-origin requests, chart availability, stylesheet count, and horizontal overflow.

## 4. Scenario inputs

| Scenario | User profile | Key inputs | Expected focus |
|---|---|---|---|
| A | Adult, normal BMI, regular lifestyle | 30 years, 68 kg, 172 cm; 2-3 L water; 7-8 h sleep; moderate activity; 45 min x 3-4 days; 9,000 steps | Healthy BMI guidance, sleep, hydration, activity guideline |
| B | Adult with obesity and low activity | 45 years, 110 kg, 170 cm; sedentary; never exercises; 0 min; 2,000 steps | Obesity guidance, gradual activity start, step increase |
| C | Adult with food allergy and dietary restriction | 28 years, 70 kg, 170 cm; vegetarian; nut allergy; moderate activity | Safety-first allergy advice, restriction-aware protein guidance, no omnivore protein advice |
| D | Adult with fluid-related medical concern | 50 years, 75 kg, 170 cm; heart disease; less than 1 L water; moderate activity | Heart-disease and fluid-balance safety, hydration suppression, low-impact activity |
| E | Adult with incomplete optional assessment | 25 years, 60 kg, 165 cm; no nutrition or lifestyle data | Graceful fallback with 3-5 recommendations |

## 5. Scenario results

| ID | Scenario | Expected result | Actual result | Status |
|---|---|---|---|---|
| A | Normal BMI and regular lifestyle | BMI normal; initial recommendations include BMI, sleep, and hydration; updated recommendations include the 150-minute activity guideline | BMI 22.99, `NORMAL_WEIGHT`; updated IDs: `BMI_HEALTHY`, `SLEEP_IN_RANGE`, `HYDRATION_MEETS_BASELINE`, `PA_MEETS_GUIDELINE`, `NUT_BALANCED` | PASS |
| B | Obesity and low activity | BMI obese; recommendations include obesity guidance, gradual activity start, and step increase | BMI 38.06, `OBESE`; IDs: `BMI_OBESE`, `SLEEP_IN_RANGE`, `HYDRATION_MEETS_BASELINE`, `PA_GRADUAL_START`, `PA_STEPS` | PASS |
| C | Allergy and dietary restriction | Initial call has no lifestyle filtering; updated call includes nut-allergy safety, restriction guidance, and plant protein; omnivore protein is filtered; safety is first | Initial IDs: `BMI_HEALTHY`, `NUT_BALANCED`, `NUT_PROTEIN_OMNI`, `GEN_SUSTAINABLE_HABITS`, `GEN_MEDICAL_DISCLAIMER`; updated IDs: `DS_ALLERGY_NUTS`, `DS_RESTRICTION_FOLLOW`, `BMI_HEALTHY`, `NUT_PROTEIN_PLANT`, `NUT_BALANCED`; first priority `MEDICAL_SAFETY` | PASS |
| D | Fluid-related medical concern | Initial hydration warning appears; updated call adds heart-disease and fluid-balance safety, suppresses all hydration advice, and suppresses strength training | Initial IDs include `HYDRATION_BELOW_BASELINE`; updated IDs: `MS_HEART_DISEASE`, `MS_FLUID_RESTRICTION`, `PA_LOW_IMPACT_MEDICAL`, `BMI_OVERWEIGHT`, `SLEEP_IN_RANGE`; no `HYDRATION_*`; no `PA_STRENGTH`; first priority `MEDICAL_SAFETY` | PASS |
| E | Incomplete optional assessment | 200 response with 3-5 recommendations and no crash | 5 recommendations: `BMI_HEALTHY`, `NUT_BALANCED`, `NUT_PROTEIN_OMNI`, `GEN_SUSTAINABLE_HABITS`, `GEN_MEDICAL_DISCLAIMER`; `clusterAssignmentAvailable: false` | PASS |
| F | Missing BMI request | HTTP 400 validation error | HTTP 400 | PASS |
| G | Existing endpoint validation | Invalid BMI, nutrition, and lifestyle payloads each return HTTP 400 | BMI 400; nutrition 400; lifestyle 400 | PASS |

**API result: 7/7 checks passed.**

## 6. Detailed observations

### 6.1 Healthy adult journey (A)

- BMI calculated as **22.99**, classified as **normal weight**.
- Nutrition assessment reported hydration at or above the estimate.
- Lifestyle assessment calculated **158 weekly exercise minutes**, satisfying the 150-minute guideline.
- Initial recommendations were: `BMI_HEALTHY`, `SLEEP_IN_RANGE`, `HYDRATION_MEETS_BASELINE`, `NUT_BALANCED`, `NUT_PROTEIN_OMNI`.
- After lifestyle data, `PA_MEETS_GUIDELINE` entered the ranked list and replaced `NUT_PROTEIN_OMNI` within the five-item cap.
- No medical-safety item was generated, which is correct for this profile.

### 6.2 Obesity and low-activity journey (B)

- BMI calculated as **38.06**, classified as **obese**.
- Lifestyle response reported **0 weekly exercise minutes** and **2,000 steps/day**.
- The engine selected both `PA_GRADUAL_START` and `PA_STEPS` alongside `BMI_OBESE`.
- The recommendations were appropriately gradual rather than prescribing an immediate high-intensity plan.

### 6.3 Allergy and dietary-restriction journey (C)

- Nutrition was intentionally omitted for this scenario so the filtering behaviour could be isolated and the plant-protein recommendation would remain inside the five-item cap. Nutrition was exercised in scenarios A, B, and D.
- The initial recommendation call did not apply lifestyle constraints and therefore contained `NUT_PROTEIN_OMNI`.
- After lifestyle data, the engine generated `DS_ALLERGY_NUTS` and `DS_RESTRICTION_FOLLOW`.
- `NUT_PROTEIN_PLANT` replaced the omnivore protein advice.
- `NUT_PROTEIN_OMNI` was absent from the updated list.
- `DS_ALLERGY_NUTS` was ranked first with priority `MEDICAL_SAFETY`.
- This confirms both allergen filtering and the safety-first ordering rule.

### 6.4 Fluid-related medical concern journey (D)

- BMI calculated as **25.95**, classified as **overweight**.
- The pre-lifestyle call included `HYDRATION_BELOW_BASELINE`, as expected for reported water intake below 1 litre.
- After reporting heart disease, the updated call returned:
  - `MS_HEART_DISEASE`
  - `MS_FLUID_RESTRICTION`
  - `PA_LOW_IMPACT_MEDICAL`
  - `BMI_OVERWEIGHT`
  - `SLEEP_IN_RANGE`
- Every `HYDRATION_*` recommendation was absent.
- `PA_STRENGTH` was absent.
- The first three items were safety-first, confirming that medical safety outranks direct personalisation.

### 6.5 Incomplete optional assessment journey (E)

- A BMI-only request was accepted without nutrition or lifestyle data.
- The response returned five recommendations and no error.
- `BMI_HEALTHY` was included.
- `clusterAssignmentAvailable` remained `false`.
- Limitations clearly explained the unavailable K-Means cluster assignment and the general-information disclaimer.
- The engine did not fabricate missing nutrition or lifestyle information.

### 6.6 Validation and regression (F-G)

- A recommendation request without `bmi` returned HTTP 400.
- Invalid BMI input returned HTTP 400.
- Invalid nutrition input returned HTTP 400.
- Invalid lifestyle input returned HTTP 400.
- Existing endpoint behaviour therefore remains intact after the Stage 20 recommendation integration.

## 7. Browser verification

| Phase | Checks | Result |
|---|---|---|
| A initial render | Results screen active; BMI displayed as 23.0; five recommendations; five reasons; rule-based badge; cluster note; five stylesheets; Chart.js loaded; no overflow | PASS |
| A refresh restoration | `#results` retained; results screen restored; BMI and five recommendations restored; session storage retained; no re-seeding before reload | PASS |
| D initial render | BMI displayed as 25.9; five recommendations; five reasons; three safety-first items; safety-first item first; cluster note; no overflow | PASS |

Additional browser results:

- Browser console errors: **0**.
- Browser console warnings: **0**.
- Same-origin request failures (4xx/5xx or network failures): **0**.
- Runtime exceptions: **0**.
- Chart.js loaded successfully and the BMI gauge canvas was present.
- `Why this:` reasons were rendered for every recommendation in both scenarios.
- The results screen had no horizontal overflow at the tested desktop viewport.
- The API mode badge displayed `Spring Boot REST API`, confirming the frontend was using the live backend rather than mock mode.

The browser displayed BMI to one decimal place (`23.0` and `25.9`), while the API returned the precise values `22.99` and `25.95`. This is intended frontend formatting and was not treated as a defect.

## 8. Backend logs

The backend started successfully on port 8080 and served the frontend from `file:frontend/index.html`.

- Spring Boot startup: successful.
- DispatcherServlet initialization: successful.
- Application `ERROR` lines: none.
- Application exceptions: none.
- Request failures: none observed.
- Java 26 emitted a non-application warning about native access for Tomcat's JNI library. This is a runtime warning from running a Java 17-targeted application on Java 26, not an integration failure.

## 9. Automated test regression

The existing Maven suite was run during Stage 21:

```text
suites = 14
tests = 84
failures = 0
errors = 0
skipped = 0
```

This includes the existing BMI controller tests and the Stage 20 rule-engine and recommendation endpoint tests.

## 10. Defects and fixes

**No integration defects were found.**

No Java, JavaScript, CSS, HTML, dataset, model, or preprocessing file was changed during Stage 21. The only adjustment made during verification was to the test expectation for the BMI display value: the frontend intentionally rounds to one decimal place, so the browser assertion was aligned with that existing display behaviour.

## 11. Final status

| Area | Status |
|---|---|
| API integration | PASS |
| Complete data cascade | PASS |
| Recommendation ranking and reasons | PASS |
| Safety priority | PASS |
| Allergy and diet filtering | PASS |
| Fluid-concern hydration suppression | PASS |
| Incomplete optional data | PASS |
| Existing endpoint regression | PASS |
| Frontend rendering | PASS |
| Session restoration after refresh | PASS |
| Browser console and network checks | PASS |
| Backend log check | PASS |
| Existing automated tests | PASS, 84/84 |

**Stage 21 is complete and the integrated application is ready for final evaluation.**

Residual limitation: the frontend rendering test used real API responses seeded into `sessionStorage` to make browser checks deterministic. The full request/response cascade itself was validated directly against the live API for all five scenarios. No browser console or network errors were observed during rendering or refresh.
