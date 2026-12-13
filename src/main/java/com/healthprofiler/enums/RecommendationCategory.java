package com.healthprofiler.enums;

public enum RecommendationCategory {

    NUTRITION("Nutrition"),
    HYDRATION("Hydration"),
    SLEEP("Sleep"),
    PHYSICAL_ACTIVITY("Physical activity"),
    RECOVERY("Recovery"),
    BMI_GUIDANCE("BMI guidance"),
    HEALTHY_AGEING("Healthy ageing"),
    MEDICAL_SAFETY("Medical safety"),
    DIETARY_RESTRICTIONS("Dietary restrictions");

    private final String label;

    RecommendationCategory(String label) {
        this.label = label;
    }

    public String getLabel() {
        return label;
    }
}
