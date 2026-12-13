package com.healthprofiler.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

public class RecommendationRequest {

    @Valid
    @NotNull(message = "BMI details are required.")
    private BMIRequest bmi;

    private NutritionAssessmentRequest nutrition;

    private LifestyleAssessmentRequest lifestyle;

    public BMIRequest getBmi() {
        return bmi;
    }

    public void setBmi(BMIRequest bmi) {
        this.bmi = bmi;
    }

    public NutritionAssessmentRequest getNutrition() {
        return nutrition;
    }

    public void setNutrition(NutritionAssessmentRequest nutrition) {
        this.nutrition = nutrition;
    }

    public LifestyleAssessmentRequest getLifestyle() {
        return lifestyle;
    }

    public void setLifestyle(LifestyleAssessmentRequest lifestyle) {
        this.lifestyle = lifestyle;
    }
}
