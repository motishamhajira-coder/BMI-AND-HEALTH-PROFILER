package com.healthprofiler.service;

import com.healthprofiler.dto.BMIResponse;
import com.healthprofiler.dto.LifestyleAssessmentRequest;
import com.healthprofiler.dto.NutritionAssessmentRequest;
import com.healthprofiler.dto.RecommendationRequest;
import com.healthprofiler.dto.RecommendationResponse;
import com.healthprofiler.enums.BMICategory;
import com.healthprofiler.enums.CalorieIntakeCategory;
import com.healthprofiler.enums.DietaryRestriction;
import com.healthprofiler.enums.ExerciseFrequency;
import com.healthprofiler.enums.FoodAllergy;
import com.healthprofiler.enums.HealthCondition;
import com.healthprofiler.enums.PhysicalActivity;
import com.healthprofiler.enums.SleepDuration;
import com.healthprofiler.enums.WaterIntake;
import com.healthprofiler.model.Recommendation;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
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
import static com.healthprofiler.service.RecommendationIds.DS_RESTRICTION_FOLLOW;
import static com.healthprofiler.service.RecommendationIds.GEN_MEDICAL_DISCLAIMER;
import static com.healthprofiler.service.RecommendationIds.GEN_SUSTAINABLE_HABITS;
import static com.healthprofiler.service.RecommendationIds.HYDRATION_AWARENESS;
import static com.healthprofiler.service.RecommendationIds.HYDRATION_BELOW_BASELINE;
import static com.healthprofiler.service.RecommendationIds.HYDRATION_MEETS_BASELINE;
import static com.healthprofiler.service.RecommendationIds.MS_ASTHMA;
import static com.healthprofiler.service.RecommendationIds.MS_DIABETES;
import static com.healthprofiler.service.RecommendationIds.MS_FLUID_RESTRICTION;
import static com.healthprofiler.service.RecommendationIds.MS_HEART_DISEASE;
import static com.healthprofiler.service.RecommendationIds.MS_HIGH_BLOOD_PRESSURE;
import static com.healthprofiler.service.RecommendationIds.MS_KIDNEY;
import static com.healthprofiler.service.RecommendationIds.MS_OTHER_CONDITION;
import static com.healthprofiler.service.RecommendationIds.MS_PCOS;
import static com.healthprofiler.service.RecommendationIds.MS_THYROID;
import static com.healthprofiler.service.RecommendationIds.NUT_BALANCED;
import static com.healthprofiler.service.RecommendationIds.NUT_BALANCED_GLUTEN_FREE;
import static com.healthprofiler.service.RecommendationIds.NUT_HIGH_INTAKE;
import static com.healthprofiler.service.RecommendationIds.NUT_INTAKE_UNSURE;
import static com.healthprofiler.service.RecommendationIds.NUT_LOW_INTAKE;
import static com.healthprofiler.service.RecommendationIds.NUT_PROTEIN_OMNI;
import static com.healthprofiler.service.RecommendationIds.NUT_PROTEIN_PLANT;
import static com.healthprofiler.service.RecommendationIds.PA_GRADUAL_START;
import static com.healthprofiler.service.RecommendationIds.PA_LOW_IMPACT_MEDICAL;
import static com.healthprofiler.service.RecommendationIds.PA_MAINTAIN;
import static com.healthprofiler.service.RecommendationIds.PA_MEETS_GUIDELINE;
import static com.healthprofiler.service.RecommendationIds.PA_STEPS;
import static com.healthprofiler.service.RecommendationIds.PA_STRENGTH;
import static com.healthprofiler.service.RecommendationIds.RECOVERY_REST_DAYS;
import static com.healthprofiler.service.RecommendationIds.SLEEP_CONSISTENT_SCHEDULE;
import static com.healthprofiler.service.RecommendationIds.SLEEP_IN_RANGE;
import static com.healthprofiler.service.RecommendationIds.SLEEP_LONG;
import static com.healthprofiler.service.RecommendationIds.SLEEP_SHORT;

@Service
public class RecommendationEngine {

    private static final int MAX_RECOMMENDATIONS = 5;
    private static final int MIN_RECOMMENDATIONS = 3;

    private static final String CLUSTER_NOTE =
            "A K-Means cluster was not assigned because the 21-feature model needs inputs this application "
                    + "does not collect. The recommendations are rule-based; the cluster profiles were used only "
                    + "as research context when designing the rule library.";

    private final BMIService bmiService;
    private final RecommendationLibrary library;

    public RecommendationEngine(BMIService bmiService, RecommendationLibrary library) {
        this.bmiService = bmiService;
        this.library = library;
    }

    public RecommendationResponse generate(RecommendationRequest request) {
        BMIResponse bmiResult = bmiService.calculate(request.getBmi());

        Integer ageValue = request.getBmi().getAge();
        boolean ageKnown = ageValue != null;
        int age = ageKnown ? ageValue : -1;
        boolean adult = ageKnown && age >= 20;

        NutritionAssessmentRequest nutrition = request.getNutrition();
        LifestyleAssessmentRequest lifestyle = request.getLifestyle();

        Set<HealthCondition> conditions = copyOf(lifestyle != null ? lifestyle.getHealthConditions() : null);
        Set<DietaryRestriction> restrictions = copyOf(lifestyle != null ? lifestyle.getDietaryRestrictions() : null);
        Set<FoodAllergy> allergies = copyOf(lifestyle != null ? lifestyle.getFoodAllergies() : null);
        conditions.remove(HealthCondition.NO_KNOWN_HEALTH_CONDITIONS);
        restrictions.remove(DietaryRestriction.NO_SPECIFIC_RESTRICTIONS);
        allergies.remove(FoodAllergy.NO_KNOWN_FOOD_ALLERGIES);

        String otherCondition = lifestyle != null ? trim(lifestyle.getOtherHealthCondition()) : "";
        String otherAllergy = lifestyle != null ? trim(lifestyle.getOtherFoodAllergy()) : "";

        boolean kidneyConcern = containsAny(otherCondition, "kidney", "renal", "dialysis");
        boolean fluidConcern = conditions.contains(HealthCondition.HEART_DISEASE)
                || kidneyConcern
                || containsAny(otherCondition, "fluid restriction", "heart failure", "liver", "cirrhosis");
        boolean limitingCondition = fluidConcern
                || conditions.contains(HealthCondition.HIGH_BLOOD_PRESSURE)
                || conditions.contains(HealthCondition.ASTHMA);

        Selection selection = new Selection(library, allergies, restrictions);

        if (conditions.contains(HealthCondition.DIABETES)) {
            selection.add(MS_DIABETES, "Because you reported diabetes.");
        }
        if (conditions.contains(HealthCondition.HIGH_BLOOD_PRESSURE)) {
            selection.add(MS_HIGH_BLOOD_PRESSURE, "Because you reported high blood pressure.");
        }
        if (conditions.contains(HealthCondition.HEART_DISEASE)) {
            selection.add(MS_HEART_DISEASE, "Because you reported heart disease.");
        }
        if (conditions.contains(HealthCondition.THYROID_DISORDERS)) {
            selection.add(MS_THYROID, "Because you reported a thyroid disorder.");
        }
        if (conditions.contains(HealthCondition.ASTHMA)) {
            selection.add(MS_ASTHMA, "Because you reported asthma.");
        }
        if (conditions.contains(HealthCondition.PCOS)) {
            selection.add(MS_PCOS, "Because you reported PCOS.");
        }
        if (conditions.contains(HealthCondition.OTHER)) {
            String detail = otherCondition.isEmpty() ? "" : " (" + otherCondition + ")";
            selection.add(MS_OTHER_CONDITION, "Because you reported another health condition" + detail + ".");
        }
        if (fluidConcern) {
            selection.add(MS_FLUID_RESTRICTION,
                    "Because a reported condition may affect fluid balance, advice to increase fluids was withheld.");
        }
        if (kidneyConcern) {
            selection.add(MS_KIDNEY, "Because your other health condition mentions a kidney-related concern.");
        }

        for (FoodAllergy allergy : allergies) {
            String id = allergyId(allergy);
            if (id != null) {
                String label = allergy == FoodAllergy.OTHER && !otherAllergy.isEmpty()
                        ? otherAllergy
                        : formatEnum(allergy);
                selection.add(id, "Because you reported a " + label + " allergy or intolerance.");
            }
        }

        if (!restrictions.isEmpty()) {
            selection.add(DS_RESTRICTION_FOLLOW,
                    "Because you reported these dietary restrictions: " + formatEnumSet(restrictions) + ".");
        }

        if (adult) {
            BMICategory category = bmiResult.getCategory();
            selection.add(bmiId(category), "Because your adult BMI is "
                    + String.format(Locale.ROOT, "%.2f", bmiResult.getBmi())
                    + ", classified as " + bmiLabel(category) + ".");
        } else if (ageKnown) {
            selection.add(BMI_AGE_GATE, "Because you are under 20, adult BMI categories were not applied.");
        }

        if (nutrition != null && nutrition.getSleepDuration() != null) {
            SleepDuration sleep = nutrition.getSleepDuration();
            switch (sleep) {
                case LESS_THAN_5_HOURS, FIVE_TO_SIX_HOURS ->
                        selection.add(SLEEP_SHORT, "Because you reported " + sleepLabel(sleep) + " of sleep.");
                case SEVEN_TO_EIGHT_HOURS ->
                        selection.add(SLEEP_IN_RANGE, "Because you reported " + sleepLabel(sleep) + " of sleep.");
                case MORE_THAN_8_HOURS ->
                        selection.add(SLEEP_LONG, "Because you reported " + sleepLabel(sleep) + " of sleep.");
            }
        }
        if (nutrition != null && Boolean.FALSE.equals(nutrition.getRegularSleepSchedule())) {
            selection.add(SLEEP_CONSISTENT_SCHEDULE, "Because you reported an irregular sleep schedule.");
        }

        if (nutrition != null && nutrition.getWaterIntake() != null && !fluidConcern) {
            WaterIntake water = nutrition.getWaterIntake();
            switch (water) {
                case LESS_THAN_1_LITRE, ONE_TO_TWO_LITRES ->
                        selection.add(HYDRATION_BELOW_BASELINE, "Because you reported " + waterLabel(water)
                                + " of water daily, which may be below the general 2-litre screening baseline.");
                case TWO_TO_THREE_LITRES, MORE_THAN_3_LITRES ->
                        selection.add(HYDRATION_MEETS_BASELINE, "Because you reported " + waterLabel(water)
                                + " of water daily, meeting the general 2-litre screening baseline.");
            }
        }
        if (!fluidConcern) {
            selection.add(HYDRATION_AWARENESS, "General reminder to sip water across the day.");
        }

        if (nutrition != null) {
            CalorieIntakeCategory calories = nutrition.getCalorieIntake();
            if (calories == CalorieIntakeCategory.UNDER_1200 || calories == CalorieIntakeCategory.C1200_1800) {
                selection.add(NUT_LOW_INTAKE, "Because you reported a daily calorie intake in the "
                        + calories.getLabel() + " range.");
            } else if (calories == CalorieIntakeCategory.C2400_3000 || calories == CalorieIntakeCategory.OVER_3000) {
                selection.add(NUT_HIGH_INTAKE, "Because you reported a daily calorie intake in the "
                        + calories.getLabel() + " range.");
            } else if (calories == null || calories == CalorieIntakeCategory.NOT_SURE) {
                selection.add(NUT_INTAKE_UNSURE, "Because a daily calorie intake estimate was not available.");
            }
        }

        boolean glutenIssue = restrictions.contains(DietaryRestriction.GLUTEN_FREE)
                || allergies.contains(FoodAllergy.WHEAT);
        selection.add(glutenIssue ? NUT_BALANCED_GLUTEN_FREE : NUT_BALANCED,
                glutenIssue
                        ? "Because a gluten-free restriction or wheat allergy was reported."
                        : "Because balanced eating is a general foundation.");

        boolean plantProtein = restrictions.contains(DietaryRestriction.VEGETARIAN)
                || restrictions.contains(DietaryRestriction.VEGAN)
                || restrictions.contains(DietaryRestriction.EGGETARIAN)
                || allergies.contains(FoodAllergy.EGGS)
                || allergies.contains(FoodAllergy.SEAFOOD);
        selection.add(plantProtein ? NUT_PROTEIN_PLANT : NUT_PROTEIN_OMNI,
                plantProtein
                        ? "Because your dietary pattern or allergies call for plant-based protein options."
                        : "Because a protein source at meals supports general nutrition.");

        boolean hasActivityDetails = lifestyle != null
                && (lifestyle.getPhysicalActivity() != null
                || lifestyle.getExerciseFrequency() != null
                || lifestyle.getDailySteps() != null);

        if (hasActivityDetails) {
            Integer weeklyMinutes = weeklyMinutes(lifestyle);
            boolean lowActivity = lifestyle.getPhysicalActivity() == PhysicalActivity.SEDENTARY
                    || lifestyle.getPhysicalActivity() == PhysicalActivity.LIGHT
                    || lifestyle.getExerciseFrequency() == ExerciseFrequency.NEVER
                    || lifestyle.getExerciseFrequency() == ExerciseFrequency.ONE_TO_TWO_DAYS
                    || (lifestyle.getDailySteps() != null && lifestyle.getDailySteps() < 5000);
            boolean meetsGuideline = weeklyMinutes != null && weeklyMinutes >= 150;

            if (lowActivity) {
                selection.add(PA_GRADUAL_START, "Because your reported activity is limited or infrequent.");
            } else if (!limitingCondition) {
                if (meetsGuideline) {
                    selection.add(PA_MEETS_GUIDELINE, "Because your reported weekly exercise time is at least 150 minutes.");
                } else {
                    selection.add(PA_MAINTAIN, "Because your activity is below the 150-minute benchmark but not in the lowest band.");
                }
            }

            if (lifestyle.getDailySteps() != null && lifestyle.getDailySteps() < 6000) {
                selection.add(PA_STEPS, "Because your reported daily steps are below 6000.");
            }

            if (limitingCondition) {
                selection.add(PA_LOW_IMPACT_MEDICAL,
                        "Because a reported health condition makes sudden intensity increases less suitable.");
            } else {
                selection.add(PA_STRENGTH, "Because strength work complements aerobic activity.");
            }

            if (lifestyle.getExerciseFrequency() == ExerciseFrequency.FIVE_TO_SIX_DAYS
                    || lifestyle.getExerciseFrequency() == ExerciseFrequency.DAILY) {
                selection.add(RECOVERY_REST_DAYS, "Because you reported training on most or all days.");
            }
        } else if (limitingCondition) {
            selection.add(PA_LOW_IMPACT_MEDICAL,
                    "Because a reported health condition makes sudden intensity increases less suitable.");
        }

        if (adult && age >= 65) {
            selection.add(AGE_65_STRENGTH_BALANCE, "Because you are 65 or older.");
        }

        selection.add(GEN_SUSTAINABLE_HABITS, "General sustainable-habit guidance.");
        selection.add(GEN_MEDICAL_DISCLAIMER, "Standard health-information disclaimer.");

        List<RecommendationResponse.RecommendationItem> items = new ArrayList<>();
        for (SelectedRecommendation selected : selection.ordered()) {
            if (items.size() >= MAX_RECOMMENDATIONS) {
                break;
            }
            items.add(toItem(selected.recommendation(), selected.reason()));
        }

        if (items.size() < MIN_RECOMMENDATIONS) {
            for (String fallbackId : List.of(HYDRATION_AWARENESS, NUT_BALANCED, PA_GRADUAL_START)) {
                if (items.size() >= MIN_RECOMMENDATIONS) {
                    break;
                }
                Recommendation fallback = library.get(fallbackId);
                if (fallback != null && items.stream().noneMatch(item -> item.id().equals(fallbackId))) {
                    items.add(toItem(fallback, "General guidance because limited personal inputs were available."));
                }
            }
        }

        List<String> limitations = new ArrayList<>();
        limitations.add("K-Means cluster assignment is unavailable because the 21-feature model requires inputs "
                + "this application does not collect.");
        limitations.add("Recommendations are general information, not medical advice.");
        if (!ageKnown) {
            limitations.add("Age was unavailable, so adult BMI categories were not applied.");
        } else if (!adult) {
            limitations.add("Adult BMI categories were not applied because the user is under 20 years old.");
        }

        BMICategory responseCategory = adult ? bmiResult.getCategory() : null;
        String responseCategoryLabel = adult ? bmiDisplayLabel(bmiResult.getCategory()) : "Not applied";
        RecommendationResponse.BmiSummary bmiSummary = new RecommendationResponse.BmiSummary(
                bmiResult.getBmi(), responseCategory, responseCategoryLabel);

        return new RecommendationResponse(
                "RULE_BASED",
                false,
                "UNAVAILABLE_INCOMPLETE_MODEL_INPUTS",
                CLUSTER_NOTE,
                adult,
                bmiSummary,
                List.copyOf(items),
                List.copyOf(limitations));
    }

    private RecommendationResponse.RecommendationItem toItem(Recommendation recommendation, String reason) {
        return new RecommendationResponse.RecommendationItem(
                recommendation.getId(),
                recommendation.getCategory(),
                recommendation.getCategory().getLabel(),
                recommendation.getText(),
                recommendation.getPriority(),
                reason);
    }

    private static Integer weeklyMinutes(LifestyleAssessmentRequest lifestyle) {
        if (lifestyle.getExerciseFrequency() == null || lifestyle.getAverageExerciseDurationMinutes() == null) {
            return null;
        }
        return (int) Math.round(
                lifestyle.getExerciseFrequency().getDays() * lifestyle.getAverageExerciseDurationMinutes());
    }

    private static String bmiId(BMICategory category) {
        return switch (category) {
            case UNDERWEIGHT -> BMI_UNDERWEIGHT;
            case NORMAL_WEIGHT -> BMI_HEALTHY;
            case OVERWEIGHT -> BMI_OVERWEIGHT;
            case OBESE -> BMI_OBESE;
        };
    }

    private static String bmiLabel(BMICategory category) {
        if (category == null) {
            return "not applied";
        }
        return switch (category) {
            case UNDERWEIGHT -> "underweight";
            case NORMAL_WEIGHT -> "normal weight";
            case OVERWEIGHT -> "overweight";
            case OBESE -> "obesity";
        };
    }

    private static String bmiDisplayLabel(BMICategory category) {
        String label = bmiLabel(category);
        return Character.toUpperCase(label.charAt(0)) + label.substring(1);
    }

    private static String allergyId(FoodAllergy allergy) {
        return switch (allergy) {
            case NUTS -> DS_ALLERGY_NUTS;
            case MILK -> DS_ALLERGY_MILK;
            case EGGS -> DS_ALLERGY_EGGS;
            case SOY -> DS_ALLERGY_SOY;
            case SEAFOOD -> DS_ALLERGY_SEAFOOD;
            case WHEAT -> DS_ALLERGY_WHEAT;
            case OTHER -> DS_ALLERGY_OTHER;
            case NO_KNOWN_FOOD_ALLERGIES -> null;
        };
    }

    private static String sleepLabel(SleepDuration sleep) {
        return switch (sleep) {
            case LESS_THAN_5_HOURS -> "less than 5 hours";
            case FIVE_TO_SIX_HOURS -> "5-6 hours";
            case SEVEN_TO_EIGHT_HOURS -> "7-8 hours";
            case MORE_THAN_8_HOURS -> "more than 8 hours";
        };
    }

    private static String waterLabel(WaterIntake water) {
        return switch (water) {
            case LESS_THAN_1_LITRE -> "less than 1 litre";
            case ONE_TO_TWO_LITRES -> "1-2 litres";
            case TWO_TO_THREE_LITRES -> "2-3 litres";
            case MORE_THAN_3_LITRES -> "more than 3 litres";
        };
    }

    private static <T> Set<T> copyOf(Collection<T> values) {
        return values == null ? new LinkedHashSet<>() : new LinkedHashSet<>(values);
    }

    private static String trim(String value) {
        return value == null ? "" : value.trim();
    }

    private static boolean containsAny(String text, String... keywords) {
        if (text == null || text.isBlank()) {
            return false;
        }
        String normalized = text.toLowerCase(Locale.ROOT);
        for (String keyword : keywords) {
            if (normalized.contains(keyword)) {
                return true;
            }
        }
        return false;
    }

    private static String formatEnum(Enum<?> value) {
        String lower = value.name().toLowerCase(Locale.ROOT).replace('_', ' ');
        return Character.toUpperCase(lower.charAt(0)) + lower.substring(1);
    }

    private static String formatEnumSet(Collection<? extends Enum<?>> values) {
        return values.stream().map(RecommendationEngine::formatEnum).collect(Collectors.joining(", "));
    }

    private record SelectedRecommendation(Recommendation recommendation, String reason) {
    }

    private static final class Selection {

        private final Map<String, SelectedRecommendation> selected = new LinkedHashMap<>();
        private final RecommendationLibrary library;
        private final Set<FoodAllergy> allergies;
        private final Set<DietaryRestriction> restrictions;

        private Selection(RecommendationLibrary library, Set<FoodAllergy> allergies,
                          Set<DietaryRestriction> restrictions) {
            this.library = library;
            this.allergies = allergies;
            this.restrictions = restrictions;
        }

        private void add(String id, String reason) {
            Recommendation recommendation = library.get(id);
            if (recommendation == null || selected.containsKey(id)) {
                return;
            }
            if (!isCompatible(recommendation, allergies, restrictions)) {
                return;
            }
            selected.put(id, new SelectedRecommendation(recommendation, reason));
        }

        private List<SelectedRecommendation> ordered() {
            List<SelectedRecommendation> ordered = new ArrayList<>(selected.values());
            ordered.sort(Comparator.comparingInt(
                    item -> item.recommendation().getPriority().getRank()));
            return ordered;
        }

        private static boolean isCompatible(Recommendation recommendation,
                                            Set<FoodAllergy> allergies,
                                            Set<DietaryRestriction> restrictions) {
            Set<String> tags = recommendation.getSafetyRestrictions();
            if (tags.isEmpty()) {
                return true;
            }
            if (tags.contains("GLUTEN") && (restrictions.contains(DietaryRestriction.GLUTEN_FREE)
                    || allergies.contains(FoodAllergy.WHEAT))) {
                return false;
            }
            if (tags.contains("DAIRY") && (restrictions.contains(DietaryRestriction.DAIRY_FREE)
                    || restrictions.contains(DietaryRestriction.LACTOSE_FREE)
                    || allergies.contains(FoodAllergy.MILK))) {
                return false;
            }
            if (tags.contains("EGGS") && (allergies.contains(FoodAllergy.EGGS)
                    || restrictions.contains(DietaryRestriction.VEGAN))) {
                return false;
            }
            if (tags.contains("SOY") && allergies.contains(FoodAllergy.SOY)) {
                return false;
            }
            if (tags.contains("NUTS") && allergies.contains(FoodAllergy.NUTS)) {
                return false;
            }
            if (tags.contains("SEAFOOD") && (allergies.contains(FoodAllergy.SEAFOOD)
                    || restrictions.contains(DietaryRestriction.VEGETARIAN)
                    || restrictions.contains(DietaryRestriction.VEGAN))) {
                return false;
            }
            if (tags.contains("ANIMAL") && (restrictions.contains(DietaryRestriction.VEGETARIAN)
                    || restrictions.contains(DietaryRestriction.VEGAN))) {
                return false;
            }
            return true;
        }
    }
}
