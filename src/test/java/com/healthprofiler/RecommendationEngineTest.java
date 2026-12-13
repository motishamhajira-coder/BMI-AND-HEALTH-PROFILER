package com.healthprofiler;

import com.healthprofiler.dto.BMIRequest;
import com.healthprofiler.dto.LifestyleAssessmentRequest;
import com.healthprofiler.dto.NutritionAssessmentRequest;
import com.healthprofiler.dto.RecommendationRequest;
import com.healthprofiler.dto.RecommendationResponse;
import com.healthprofiler.enums.ActivityLevel;
import com.healthprofiler.enums.BiologicalSex;
import com.healthprofiler.enums.CalorieIntakeCategory;
import com.healthprofiler.enums.DietaryRestriction;
import com.healthprofiler.enums.ExerciseFrequency;
import com.healthprofiler.enums.ExerciseType;
import com.healthprofiler.enums.FoodAllergy;
import com.healthprofiler.enums.HealthCondition;
import com.healthprofiler.enums.HeightUnit;
import com.healthprofiler.enums.PhysicalActivity;
import com.healthprofiler.enums.RecommendationCategory;
import com.healthprofiler.enums.SleepDuration;
import com.healthprofiler.enums.WaterIntake;
import com.healthprofiler.enums.WeightUnit;
import com.healthprofiler.service.BMIService;
import com.healthprofiler.service.RecommendationEngine;
import com.healthprofiler.service.RecommendationLibrary;
import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import static com.healthprofiler.service.RecommendationIds.AGE_65_STRENGTH_BALANCE;
import static com.healthprofiler.service.RecommendationIds.BMI_AGE_GATE;
import static com.healthprofiler.service.RecommendationIds.BMI_HEALTHY;
import static com.healthprofiler.service.RecommendationIds.BMI_OBESE;
import static com.healthprofiler.service.RecommendationIds.BMI_OVERWEIGHT;
import static com.healthprofiler.service.RecommendationIds.BMI_UNDERWEIGHT;
import static com.healthprofiler.service.RecommendationIds.DS_ALLERGY_EGGS;
import static com.healthprofiler.service.RecommendationIds.DS_ALLERGY_MILK;
import static com.healthprofiler.service.RecommendationIds.DS_ALLERGY_NUTS;
import static com.healthprofiler.service.RecommendationIds.DS_ALLERGY_OTHER;
import static com.healthprofiler.service.RecommendationIds.DS_ALLERGY_SEAFOOD;
import static com.healthprofiler.service.RecommendationIds.DS_ALLERGY_SOY;
import static com.healthprofiler.service.RecommendationIds.DS_ALLERGY_WHEAT;
import static com.healthprofiler.service.RecommendationIds.HYDRATION_BELOW_BASELINE;
import static com.healthprofiler.service.RecommendationIds.HYDRATION_MEETS_BASELINE;
import static com.healthprofiler.service.RecommendationIds.MS_DIABETES;
import static com.healthprofiler.service.RecommendationIds.MS_FLUID_RESTRICTION;
import static com.healthprofiler.service.RecommendationIds.MS_HEART_DISEASE;
import static com.healthprofiler.service.RecommendationIds.NUT_BALANCED;
import static com.healthprofiler.service.RecommendationIds.NUT_BALANCED_GLUTEN_FREE;
import static com.healthprofiler.service.RecommendationIds.NUT_HIGH_INTAKE;
import static com.healthprofiler.service.RecommendationIds.NUT_INTAKE_UNSURE;
import static com.healthprofiler.service.RecommendationIds.NUT_LOW_INTAKE;
import static com.healthprofiler.service.RecommendationIds.NUT_PROTEIN_OMNI;
import static com.healthprofiler.service.RecommendationIds.NUT_PROTEIN_PLANT;
import static com.healthprofiler.service.RecommendationIds.PA_LOW_IMPACT_MEDICAL;
import static com.healthprofiler.service.RecommendationIds.PA_STRENGTH;
import static com.healthprofiler.service.RecommendationIds.RECOVERY_REST_DAYS;
import static com.healthprofiler.service.RecommendationIds.SLEEP_CONSISTENT_SCHEDULE;
import static com.healthprofiler.service.RecommendationIds.SLEEP_SHORT;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RecommendationEngineTest {

    private final RecommendationEngine engine =
            new RecommendationEngine(new BMIService(), new RecommendationLibrary());

    @Test
    void defaultRunReturnsRuleBasedRecommendationsWithoutCluster() {
        RecommendationRequest request = request(70, 30);
        request.setNutrition(nutrition(WaterIntake.ONE_TO_TWO_LITRES,
                SleepDuration.SEVEN_TO_EIGHT_HOURS, true, CalorieIntakeCategory.C1800_2400));

        RecommendationResponse response = engine.generate(request);

        assertEquals("RULE_BASED", response.status());
        assertFalse(response.clusterAssignmentAvailable());
        assertEquals("UNAVAILABLE_INCOMPLETE_MODEL_INPUTS", response.clusterStatus());
        assertTrue(response.clusterNote().contains("K-Means"));
        assertTrue(response.adultBmiCategoriesApplied());
        assertTrue(response.recommendations().size() >= 3);
        assertTrue(response.recommendations().size() <= 5);
        assertEquals(response.recommendations().size(), ids(response).size());
        assertTrue(response.limitations().stream().anyMatch(item -> item.contains("K-Means")));
    }

    @Test
    void adultBmiCategoriesMapToGuidance() {
        assertTrue(ids(engine.generate(request(52, 30))).contains(BMI_UNDERWEIGHT));
        assertTrue(ids(engine.generate(request(67.5, 30))).contains(BMI_HEALTHY));

        RecommendationResponse overweight = engine.generate(request(82.7, 30));
        assertTrue(ids(overweight).contains(BMI_OVERWEIGHT));
        assertEquals("Overweight", overweight.bmi().categoryLabel());

        assertTrue(ids(engine.generate(request(107, 30))).contains(BMI_OBESE));
    }

    @Test
    void underTwentySkipsAdultBmiCategories() {
        RecommendationResponse response = engine.generate(request(70, 16));

        assertFalse(response.adultBmiCategoriesApplied());
        assertNull(response.bmi().category());
        assertEquals("Not applied", response.bmi().categoryLabel());
        assertFalse(ids(response).contains(BMI_HEALTHY));
        assertTrue(ids(response).contains(BMI_AGE_GATE));
        assertTrue(response.limitations().stream().anyMatch(item -> item.contains("under 20")));
    }

    @Test
    void shortAndIrregularSleepAddsSleepGuidance() {
        RecommendationRequest request = request(70, 30);
        request.setNutrition(nutrition(WaterIntake.LESS_THAN_1_LITRE,
                SleepDuration.LESS_THAN_5_HOURS, false, CalorieIntakeCategory.C1800_2400));

        Set<String> ids = ids(engine.generate(request));

        assertTrue(ids.contains(SLEEP_SHORT));
        assertTrue(ids.contains(SLEEP_CONSISTENT_SCHEDULE));
    }

    @Test
    void hydrationGuidanceFollowsReportedIntake() {
        RecommendationRequest low = request(70, 30);
        low.setNutrition(nutrition(WaterIntake.LESS_THAN_1_LITRE,
                SleepDuration.SEVEN_TO_EIGHT_HOURS, true, CalorieIntakeCategory.C1800_2400));
        Set<String> lowIds = ids(engine.generate(low));
        assertTrue(lowIds.contains(HYDRATION_BELOW_BASELINE));
        assertFalse(lowIds.contains(HYDRATION_MEETS_BASELINE));

        RecommendationRequest high = request(70, 30);
        high.setNutrition(nutrition(WaterIntake.MORE_THAN_3_LITRES,
                SleepDuration.SEVEN_TO_EIGHT_HOURS, true, CalorieIntakeCategory.C1800_2400));
        Set<String> highIds = ids(engine.generate(high));
        assertTrue(highIds.contains(HYDRATION_MEETS_BASELINE));
        assertFalse(highIds.contains(HYDRATION_BELOW_BASELINE));
    }

    @Test
    void calorieCategoriesAddSpecificGuidance() {
        RecommendationRequest low = request(70, 30);
        low.setNutrition(nutrition(WaterIntake.ONE_TO_TWO_LITRES,
                SleepDuration.SEVEN_TO_EIGHT_HOURS, true, CalorieIntakeCategory.UNDER_1200));
        assertTrue(ids(engine.generate(low)).contains(NUT_LOW_INTAKE));

        RecommendationRequest high = request(70, 30);
        high.setNutrition(nutrition(WaterIntake.ONE_TO_TWO_LITRES,
                SleepDuration.SEVEN_TO_EIGHT_HOURS, true, CalorieIntakeCategory.OVER_3000));
        assertTrue(ids(engine.generate(high)).contains(NUT_HIGH_INTAKE));

        RecommendationRequest unsure = request(70, 30);
        unsure.setNutrition(nutrition(WaterIntake.ONE_TO_TWO_LITRES,
                SleepDuration.SEVEN_TO_EIGHT_HOURS, true, CalorieIntakeCategory.NOT_SURE));
        assertTrue(ids(engine.generate(unsure)).contains(NUT_INTAKE_UNSURE));
    }

    @Test
    void medicalConditionsAreSafetyFirst() {
        RecommendationRequest request = request(70, 30);
        LifestyleAssessmentRequest lifestyle = healthyLifestyle();
        lifestyle.setHealthConditions(Set.of(HealthCondition.DIABETES));
        request.setLifestyle(lifestyle);

        RecommendationResponse response = engine.generate(request);

        assertEquals(RecommendationCategory.MEDICAL_SAFETY, response.recommendations().get(0).category());
        assertTrue(ids(response).contains(MS_DIABETES));
    }

    @Test
    void fluidConcernSuppressesFluidIncreaseAndIntensity() {
        RecommendationRequest request = request(70, 30);
        request.setNutrition(nutrition(WaterIntake.LESS_THAN_1_LITRE,
                SleepDuration.SEVEN_TO_EIGHT_HOURS, true, CalorieIntakeCategory.C1800_2400));
        LifestyleAssessmentRequest lifestyle = healthyLifestyle();
        lifestyle.setHealthConditions(Set.of(HealthCondition.HEART_DISEASE));
        request.setLifestyle(lifestyle);

        Set<String> ids = ids(engine.generate(request));

        assertTrue(ids.contains(MS_HEART_DISEASE));
        assertTrue(ids.contains(MS_FLUID_RESTRICTION));
        assertFalse(ids.contains(HYDRATION_BELOW_BASELINE));
        assertFalse(ids.contains(HYDRATION_MEETS_BASELINE));
        assertTrue(ids.contains(PA_LOW_IMPACT_MEDICAL));
        assertFalse(ids.contains(PA_STRENGTH));
    }

    @Test
    void veganAndNutAllergyFilterFoodGuidance() {
        RecommendationRequest request = request(70, 30);
        LifestyleAssessmentRequest lifestyle = healthyLifestyle();
        lifestyle.setDietaryRestrictions(Set.of(DietaryRestriction.VEGAN));
        lifestyle.setFoodAllergies(Set.of(FoodAllergy.NUTS));
        request.setLifestyle(lifestyle);

        Set<String> ids = ids(engine.generate(request));

        assertTrue(ids.contains(DS_ALLERGY_NUTS));
        assertTrue(ids.contains(NUT_PROTEIN_PLANT));
        assertFalse(ids.contains(NUT_PROTEIN_OMNI));
    }

    @Test
    void glutenFreeUsesGlutenFreeBalancedGuidance() {
        RecommendationRequest request = request(70, 30);
        LifestyleAssessmentRequest lifestyle = healthyLifestyle();
        lifestyle.setDietaryRestrictions(Set.of(DietaryRestriction.GLUTEN_FREE));
        request.setLifestyle(lifestyle);

        Set<String> ids = ids(engine.generate(request));

        assertTrue(ids.contains(NUT_BALANCED_GLUTEN_FREE));
        assertFalse(ids.contains(NUT_BALANCED));
    }

    @Test
    void highFrequencyAddsRecoveryGuidance() {
        RecommendationRequest request = request(70, 30);
        LifestyleAssessmentRequest lifestyle = healthyLifestyle();
        lifestyle.setExerciseFrequency(ExerciseFrequency.DAILY);
        lifestyle.setAverageExerciseDurationMinutes(60);
        request.setLifestyle(lifestyle);

        assertTrue(ids(engine.generate(request)).contains(RECOVERY_REST_DAYS));
    }

    @Test
    void age65AddsHealthyAgeingGuidance() {
        assertTrue(ids(engine.generate(request(70, 70))).contains(AGE_65_STRENGTH_BALANCE));
    }

    @Test
    void missingNutritionStillReturnsUsableResponse() {
        RecommendationResponse response = engine.generate(request(70, 30));

        assertTrue(response.recommendations().size() >= 3);
        assertTrue(response.recommendations().size() <= 5);
        assertTrue(ids(response).contains(NUT_BALANCED));
    }

    @Test
    void allergenSelectionMapsToSafetyGuidance() {
        Map<FoodAllergy, String> expected = Map.of(
                FoodAllergy.NUTS, DS_ALLERGY_NUTS,
                FoodAllergy.MILK, DS_ALLERGY_MILK,
                FoodAllergy.EGGS, DS_ALLERGY_EGGS,
                FoodAllergy.SOY, DS_ALLERGY_SOY,
                FoodAllergy.SEAFOOD, DS_ALLERGY_SEAFOOD,
                FoodAllergy.WHEAT, DS_ALLERGY_WHEAT,
                FoodAllergy.OTHER, DS_ALLERGY_OTHER);

        for (Map.Entry<FoodAllergy, String> entry : expected.entrySet()) {
            RecommendationRequest request = request(70, 30);
            LifestyleAssessmentRequest lifestyle = healthyLifestyle();
            lifestyle.setFoodAllergies(Set.of(entry.getKey()));
            request.setLifestyle(lifestyle);

            assertTrue(ids(engine.generate(request)).contains(entry.getValue()),
                    "Missing guidance for " + entry.getKey());
        }
    }

    @Test
    void everyWaterAndSleepCombinationIsHandled() {
        for (WaterIntake water : WaterIntake.values()) {
            for (SleepDuration sleep : SleepDuration.values()) {
                RecommendationRequest request = request(70, 30);
                request.setNutrition(nutrition(water, sleep, false, CalorieIntakeCategory.C1800_2400));
                RecommendationResponse response = engine.generate(request);
                assertTrue(response.recommendations().size() >= 3);
                assertTrue(response.recommendations().size() <= 5);
            }
        }
    }

    @Test
    void recommendationsAreDeduplicated() {
        RecommendationRequest request = request(70, 30);
        request.setNutrition(nutrition(WaterIntake.LESS_THAN_1_LITRE,
                SleepDuration.LESS_THAN_5_HOURS, false, CalorieIntakeCategory.OVER_3000));
        LifestyleAssessmentRequest lifestyle = healthyLifestyle();
        lifestyle.setHealthConditions(Set.of(HealthCondition.DIABETES,
                HealthCondition.HIGH_BLOOD_PRESSURE));
        request.setLifestyle(lifestyle);

        RecommendationResponse response = engine.generate(request);
        assertEquals(response.recommendations().size(), ids(response).size());
    }

    private RecommendationRequest request(double weightKg, int age) {
        BMIRequest bmi = new BMIRequest();
        bmi.setAge(age);
        bmi.setWeight(weightKg);
        bmi.setWeightUnit(WeightUnit.KG);
        bmi.setHeight(175.0);
        bmi.setHeightUnit(HeightUnit.CM);
        bmi.setSex(BiologicalSex.FEMALE);
        bmi.setActivityLevel(ActivityLevel.MODERATELY_ACTIVE);

        RecommendationRequest request = new RecommendationRequest();
        request.setBmi(bmi);
        return request;
    }

    private NutritionAssessmentRequest nutrition(WaterIntake water, SleepDuration sleep,
                                                 boolean regular, CalorieIntakeCategory calories) {
        NutritionAssessmentRequest nutrition = new NutritionAssessmentRequest();
        nutrition.setWaterIntake(water);
        nutrition.setSleepDuration(sleep);
        nutrition.setRegularSleepSchedule(regular);
        nutrition.setCalorieIntake(calories);
        nutrition.setDailyCaloriesConsumed(2100d);
        nutrition.setDailyCalories(2200d);
        return nutrition;
    }

    private LifestyleAssessmentRequest healthyLifestyle() {
        LifestyleAssessmentRequest lifestyle = new LifestyleAssessmentRequest();
        lifestyle.setPhysicalActivity(PhysicalActivity.MODERATE);
        lifestyle.setExerciseFrequency(ExerciseFrequency.THREE_TO_FOUR_DAYS);
        lifestyle.setAverageExerciseDurationMinutes(40);
        lifestyle.setExerciseType(ExerciseType.WALKING);
        lifestyle.setDailySteps(8000);
        lifestyle.setHealthConditions(new HashSet<>(Set.of(HealthCondition.NO_KNOWN_HEALTH_CONDITIONS)));
        lifestyle.setDietaryRestrictions(new HashSet<>(Set.of(DietaryRestriction.NO_SPECIFIC_RESTRICTIONS)));
        lifestyle.setFoodAllergies(new HashSet<>(Set.of(FoodAllergy.NO_KNOWN_FOOD_ALLERGIES)));
        return lifestyle;
    }

    private Set<String> ids(RecommendationResponse response) {
        return response.recommendations().stream()
                .map(RecommendationResponse.RecommendationItem::id)
                .collect(Collectors.toSet());
    }
}
