package com.healthprofiler.enums;

public enum CalorieIntakeCategory {

    UNDER_1200("Under 1,200 kcal"),
    C1200_1800("1,200-1,800 kcal"),
    C1800_2400("1,800-2,400 kcal"),
    C2400_3000("2,400-3,000 kcal"),
    OVER_3000("Over 3,000 kcal"),
    NOT_SURE("Not sure");

    private final String label;

    CalorieIntakeCategory(String label) {
        this.label = label;
    }

    public String getLabel() {
        return label;
    }
}
