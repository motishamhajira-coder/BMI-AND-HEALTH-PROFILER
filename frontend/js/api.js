/**
 * NutriPlate — api.js
 * Fetch wrappers for the Spring Boot REST API + optional mock mode switch.
 */

import { mockApi } from './mockApi.js';

export class ApiError extends Error {
  constructor(message, { status = 0, details = [] } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

const CALORIE_CHOICE_TO_KCAL = {
  UNDER_1200: 1000,
  C1200_1800: 1500,
  C1800_2400: 2100,
  C2400_3000: 2700,
  OVER_3000: 3250,
  NOT_SURE: null
};

export function createApiClient(config) {
  async function postJson(endpoint, body) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), config.REQUEST_TIMEOUT_MS || 12000);

    let response;
    try {
      response = await fetch(`${config.API_BASE_URL}${endpoint}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json'
        },
        body: JSON.stringify(body),
        signal: controller.signal
      });
    } catch (err) {
      const timedOut = err?.name === 'AbortError';
      throw new ApiError(
        timedOut
          ? 'The server took too long to respond.'
          : `Could not connect to the Spring Boot server (${config.API_BASE_URL || window.location.origin}).`
      );
    } finally {
      clearTimeout(timer);
    }

    let data = null;
    try {
      data = await response.json();
    } catch (_) {
      /* non-JSON or empty response */
    }

    if (!response.ok) {
      const details = Array.isArray(data?.details) ? data.details : [];
      throw new ApiError(
        data?.message || `Server returned HTTP ${response.status}.`,
        { status: response.status, details }
      );
    }

    if (!data) {
      throw new ApiError('The server returned an empty JSON response.', { status: response.status });
    }
    return data;
  }

  function buildBmiPayload(page1) {
    return {
      age: Number(page1.age),
      weight: Number(page1.weight),
      weightUnit: page1.weightUnit,
      height: page1.heightUnit === 'FEET' ? Number(page1.heightFt) : Number(page1.heightCm),
      heightUnit: page1.heightUnit,
      ...(page1.heightUnit === 'FEET' ? { heightInches: Number(page1.heightIn || 0) } : {}),
      ...(page1.sex ? { sex: page1.sex } : {}),
      ...(page1.activityLevel ? { activityLevel: page1.activityLevel } : {})
    };
  }

  function buildNutritionPayload(page2, dailyCaloriesEstimate) {
    return {
      waterIntake: page2.waterIntake,
      calorieIntake: page2.calorieIntake || null,
      dailyCaloriesConsumed: CALORIE_CHOICE_TO_KCAL[page2.calorieIntake] ?? null,
      dailyCalories: dailyCaloriesEstimate ?? null,
      sleepDuration: page2.sleepHours,
      regularSleepSchedule: page2.sleepSchedule === 'REGULAR'
    };
  }

  function buildLifestylePayload(life) {
    const primaryExType = Array.isArray(life.exerciseTypes) && life.exerciseTypes.length > 0
      ? life.exerciseTypes[0]
      : 'WALKING';

    return {
      physicalActivity: life.activityLevel,
      exerciseFrequency: life.exerciseFrequency,
      averageExerciseDurationMinutes: Number(life.exerciseDurationMin),
      exerciseType: primaryExType,
      dailySteps: Number(life.dailySteps),
      healthConditions: life.conditions,
      otherHealthCondition: life.otherCondition?.trim() || null,
      dietaryRestrictions: life.dietaryRestrictions,
      otherDietaryRestriction: life.otherDiet?.trim() || null,
      foodAllergies: life.allergies,
      otherFoodAllergy: life.otherAllergy?.trim() || null
    };
  }

  function buildRecommendationPayload(page1, page2, life, dailyCaloriesEstimate) {
    return {
      bmi: buildBmiPayload(page1),
      nutrition: page2 ? buildNutritionPayload(page2, dailyCaloriesEstimate) : null,
      lifestyle: life ? buildLifestylePayload(life) : null
    };
  }

  return {
    async calculateBmi(page1) {
      const payload = buildBmiPayload(page1);
      if (config.USE_MOCK) return mockApi.calculateBmi(payload);
      return postJson('/api/bmi/calculate', payload);
    },

    async runHealthAssessment(page1, page2) {
      const bmiPayload = buildBmiPayload(page1);
      const bmiResult = config.USE_MOCK
        ? await mockApi.calculateBmi(bmiPayload)
        : await postJson('/api/bmi/calculate', bmiPayload);

      const nutritionPayload = buildNutritionPayload(page2, bmiResult.dailyCalories);
      const nutritionResult = config.USE_MOCK
        ? await mockApi.assessNutrition(nutritionPayload)
        : await postJson('/api/nutrition/assess', nutritionPayload);

      let recommendationResult = null;
      try {
        const recommendationPayload = buildRecommendationPayload(page1, page2, null, bmiResult.dailyCalories);
        recommendationResult = config.USE_MOCK
          ? await mockApi.generateRecommendations(recommendationPayload)
          : await postJson('/api/recommendations/generate', recommendationPayload);
      } catch (err) {
        console.warn('Recommendation generation was unavailable; showing assessment results only.', err);
      }

      return { bmiResult, nutritionResult, recommendationResult };
    },

    async assessLifestyle(life) {
      const payload = buildLifestylePayload(life);
      if (config.USE_MOCK) return mockApi.assessLifestyle(payload);
      return postJson('/api/lifestyle/assess', payload);
    },

    async generateRecommendations(page1, page2, life, dailyCaloriesEstimate) {
      const payload = buildRecommendationPayload(page1, page2, life, dailyCaloriesEstimate);
      if (config.USE_MOCK) return mockApi.generateRecommendations(payload);
      return postJson('/api/recommendations/generate', payload);
    }
  };
}
