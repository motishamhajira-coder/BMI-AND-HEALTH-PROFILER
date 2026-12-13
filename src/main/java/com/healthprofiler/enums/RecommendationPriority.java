package com.healthprofiler.enums;

public enum RecommendationPriority {

    MEDICAL_SAFETY(1),
    DIRECT(2),
    GENERAL(3),
    CONTEXTUAL(4);

    private final int rank;

    RecommendationPriority(int rank) {
        this.rank = rank;
    }

    public int getRank() {
        return rank;
    }
}
