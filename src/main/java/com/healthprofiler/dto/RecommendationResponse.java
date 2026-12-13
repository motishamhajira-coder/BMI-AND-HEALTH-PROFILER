package com.healthprofiler.dto;

import com.healthprofiler.enums.BMICategory;
import com.healthprofiler.enums.RecommendationCategory;
import com.healthprofiler.enums.RecommendationPriority;

import java.util.List;

public record RecommendationResponse(
        String status,
        boolean clusterAssignmentAvailable,
        String clusterStatus,
        String clusterNote,
        boolean adultBmiCategoriesApplied,
        BmiSummary bmi,
        List<RecommendationItem> recommendations,
        List<String> limitations) {

    public record BmiSummary(
            double value,
            BMICategory category,
            String categoryLabel) {
    }

    public record RecommendationItem(
            String id,
            RecommendationCategory category,
            String categoryLabel,
            String text,
            RecommendationPriority priority,
            String reason) {
    }
}
