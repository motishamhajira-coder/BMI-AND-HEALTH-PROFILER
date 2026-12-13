package com.healthprofiler.model;

import com.healthprofiler.enums.BMICategory;
import com.healthprofiler.enums.HealthCondition;
import com.healthprofiler.enums.RecommendationCategory;
import com.healthprofiler.enums.RecommendationPriority;

import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.Set;

public final class Recommendation {

    private final String id;
    private final RecommendationCategory category;
    private final String text;
    private final String triggeringRule;
    private final Set<BMICategory> applicableBmiCategories;
    private final Set<HealthCondition> applicableConditions;
    private final Set<String> safetyRestrictions;
    private final RecommendationPriority priority;
    private final String evidenceSource;

    private Recommendation(Builder builder) {
        this.id = builder.id;
        this.category = builder.category;
        this.text = builder.text;
        this.triggeringRule = builder.triggeringRule;
        this.applicableBmiCategories = Collections.unmodifiableSet(new LinkedHashSet<>(builder.applicableBmiCategories));
        this.applicableConditions = Collections.unmodifiableSet(new LinkedHashSet<>(builder.applicableConditions));
        this.safetyRestrictions = Collections.unmodifiableSet(new LinkedHashSet<>(builder.safetyRestrictions));
        this.priority = builder.priority;
        this.evidenceSource = builder.evidenceSource;
    }

    public static Builder builder(String id, RecommendationCategory category, String text) {
        return new Builder(id, category, text);
    }

    public String getId() {
        return id;
    }

    public RecommendationCategory getCategory() {
        return category;
    }

    public String getText() {
        return text;
    }

    public String getTriggeringRule() {
        return triggeringRule;
    }

    public Set<BMICategory> getApplicableBmiCategories() {
        return applicableBmiCategories;
    }

    public Set<HealthCondition> getApplicableConditions() {
        return applicableConditions;
    }

    public Set<String> getSafetyRestrictions() {
        return safetyRestrictions;
    }

    public RecommendationPriority getPriority() {
        return priority;
    }

    public String getEvidenceSource() {
        return evidenceSource;
    }

    public static final class Builder {

        private final String id;
        private final RecommendationCategory category;
        private final String text;
        private String triggeringRule = "";
        private Set<BMICategory> applicableBmiCategories = Set.of();
        private Set<HealthCondition> applicableConditions = Set.of();
        private Set<String> safetyRestrictions = Set.of();
        private RecommendationPriority priority = RecommendationPriority.GENERAL;
        private String evidenceSource = "";

        private Builder(String id, RecommendationCategory category, String text) {
            this.id = id;
            this.category = category;
            this.text = text;
        }

        public Builder rule(String triggeringRule) {
            this.triggeringRule = triggeringRule;
            return this;
        }

        public Builder bmi(BMICategory... categories) {
            this.applicableBmiCategories = Set.of(categories);
            return this;
        }

        public Builder conditions(HealthCondition... conditions) {
            this.applicableConditions = Set.of(conditions);
            return this;
        }

        public Builder restrictions(String... restrictions) {
            this.safetyRestrictions = Set.of(restrictions);
            return this;
        }

        public Builder priority(RecommendationPriority priority) {
            this.priority = priority;
            return this;
        }

        public Builder source(String evidenceSource) {
            this.evidenceSource = evidenceSource;
            return this;
        }

        public Recommendation build() {
            return new Recommendation(this);
        }
    }
}
