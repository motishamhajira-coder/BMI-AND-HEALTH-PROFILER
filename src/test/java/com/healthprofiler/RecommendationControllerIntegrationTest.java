package com.healthprofiler;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.healthprofiler.dto.BMIRequest;
import com.healthprofiler.dto.LifestyleAssessmentRequest;
import com.healthprofiler.dto.NutritionAssessmentRequest;
import com.healthprofiler.dto.RecommendationRequest;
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
import com.healthprofiler.enums.SleepDuration;
import com.healthprofiler.enums.WaterIntake;
import com.healthprofiler.enums.WeightUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import java.util.Set;

import static org.hamcrest.Matchers.greaterThanOrEqualTo;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class RecommendationControllerIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    ObjectMapper mapper;

    @Test
    void generateReturnsRuleBasedRecommendations() throws Exception {
        RecommendationRequest request = fullRequest();

        mvc.perform(post("/api/recommendations/generate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(request)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("RULE_BASED"))
                .andExpect(jsonPath("$.clusterAssignmentAvailable").value(false))
                .andExpect(jsonPath("$.adultBmiCategoriesApplied").value(true))
                .andExpect(jsonPath("$.recommendations.length()", greaterThanOrEqualTo(3)))
                .andExpect(jsonPath("$.recommendations[0].category").isNotEmpty())
                .andExpect(jsonPath("$.recommendations[0].reason").isNotEmpty());
    }

    @Test
    void generateWithoutLifestyleStillReturnsRecommendations() throws Exception {
        RecommendationRequest request = fullRequest();
        request.setLifestyle(null);

        mvc.perform(post("/api/recommendations/generate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(request)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.recommendations.length()", greaterThanOrEqualTo(3)));
    }

    @Test
    void generateRejectsMissingBmi() throws Exception {
        RecommendationRequest request = new RecommendationRequest();
        request.setNutrition(new NutritionAssessmentRequest());

        mvc.perform(post("/api/recommendations/generate")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(request)))
                .andExpect(status().isBadRequest());
    }

    private RecommendationRequest fullRequest() {
        BMIRequest bmi = new BMIRequest();
        bmi.setAge(30);
        bmi.setWeight(70.0);
        bmi.setWeightUnit(WeightUnit.KG);
        bmi.setHeight(175.0);
        bmi.setHeightUnit(HeightUnit.CM);
        bmi.setSex(BiologicalSex.FEMALE);
        bmi.setActivityLevel(ActivityLevel.MODERATELY_ACTIVE);

        NutritionAssessmentRequest nutrition = new NutritionAssessmentRequest();
        nutrition.setWaterIntake(WaterIntake.ONE_TO_TWO_LITRES);
        nutrition.setCalorieIntake(CalorieIntakeCategory.C1800_2400);
        nutrition.setDailyCaloriesConsumed(2100d);
        nutrition.setDailyCalories(2200d);
        nutrition.setSleepDuration(SleepDuration.SEVEN_TO_EIGHT_HOURS);
        nutrition.setRegularSleepSchedule(true);

        LifestyleAssessmentRequest lifestyle = new LifestyleAssessmentRequest();
        lifestyle.setPhysicalActivity(PhysicalActivity.MODERATE);
        lifestyle.setExerciseFrequency(ExerciseFrequency.THREE_TO_FOUR_DAYS);
        lifestyle.setAverageExerciseDurationMinutes(40);
        lifestyle.setExerciseType(ExerciseType.WALKING);
        lifestyle.setDailySteps(8000);
        lifestyle.setHealthConditions(Set.of(HealthCondition.DIABETES));
        lifestyle.setDietaryRestrictions(Set.of(DietaryRestriction.VEGETARIAN));
        lifestyle.setFoodAllergies(Set.of(FoodAllergy.NUTS));

        RecommendationRequest request = new RecommendationRequest();
        request.setBmi(bmi);
        request.setNutrition(nutrition);
        request.setLifestyle(lifestyle);
        return request;
    }
}
