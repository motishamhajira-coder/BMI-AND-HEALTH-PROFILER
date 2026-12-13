/**
 * NutriPlate — mockApi.js
 * Standalone realistic mock responses matching the exact Spring Boot REST DTOs.
 */

import { classifyBmi, feetInchesToCm, lbsToKg } from './validation.js';

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const ACTIVITY_PAL = {
  SEDENTARY: 1.2,
  LIGHTLY_ACTIVE: 1.375,
  MODERATELY_ACTIVE: 1.55,
  VERY_ACTIVE: 1.725,
  EXTRA_ACTIVE: 1.9
};

const FREQ_DAYS = {
  NEVER: 0,
  ONE_TO_TWO_DAYS: 1.5,
  THREE_TO_FOUR_DAYS: 3.5,
  FIVE_TO_SIX_DAYS: 5.5,
  DAILY: 7
};

export const mockApi = {
  async calculateBmi(payload) {
    await delay(260);

    const weightKg = payload.weightUnit === 'LBS' ? lbsToKg(payload.weight) : Number(payload.weight);
    const heightCm = payload.heightUnit === 'FEET'
      ? feetInchesToCm(Number(payload.height), Number(payload.heightInches || 0))
      : Number(payload.height);
    const heightM = heightCm / 100;

    const bmi = Math.round((weightKg / (heightM * heightM)) * 100) / 100;
    const band = classifyBmi(bmi);

    const minKg = Math.round(18.5 * heightM * heightM * 10) / 10;
    const maxKg = Math.round(24.9 * heightM * heightM * 10) / 10;

    let bmr = null;
    let dailyCalories = null;
    let calorieStatus = 'PENDING_SEX';

    if (payload.sex) {
      const base = 10 * weightKg + 6.25 * heightCm - 5 * Number(payload.age);
      bmr = Math.round(payload.sex === 'MALE' ? base + 5 : base - 161);
      if (payload.activityLevel && ACTIVITY_PAL[payload.activityLevel]) {
        dailyCalories = Math.round(bmr * ACTIVITY_PAL[payload.activityLevel]);
        calorieStatus = 'CALCULATED';
      } else {
        calorieStatus = 'BMR_ONLY';
      }
    }

    const minL = Math.round(((weightKg * 30) / 1000) * 10) / 10;
    const maxL = Math.round(((weightKg * 35) / 1000) * 10) / 10;

    const explanations = {
      UNDERWEIGHT: 'Your BMI is below the 18.5 reference mark. Nutrient-dense meals and gentle strength habits can help support healthy mass.',
      NORMAL_WEIGHT: 'Your BMI sits within the 18.5–24.9 reference range, suggesting a balanced weight relative to your height.',
      OVERWEIGHT: 'Your BMI sits in the 25.0–29.9 range. Consistent movement, sleep, and balanced plates support overall well-being.',
      OBESE: 'Your BMI is 30.0 or higher. Consider discussing personalized goals and screening with a healthcare professional.'
    };

    const recommendations = [
      'Pair whole foods, colorful vegetables, and steady hydration across the day.',
      'Use BMI alongside waist fit, energy, sleep, and activity rather than in isolation.'
    ];

    return {
      bmi,
      category: band.key,
      colour: band.color,
      explanation: explanations[band.key],
      healthyWeightRange: { minimumKg: minKg, maximumKg: maxKg },
      bmr,
      dailyCalories,
      calorieStatus,
      dailyWater: {
        minimumLitres: minL,
        maximumLitres: maxL,
        note: 'General estimate (30–35 ml/kg). Actual fluid needs vary by climate and activity.'
      },
      recommendations,
      disclaimer: 'BMI is a general screening indicator, not a medical diagnosis.'
    };
  },

  async assessNutrition(payload) {
    await delay(240);

    const ranges = {
      LESS_THAN_1_LITRE: [0, 1],
      ONE_TO_TWO_LITRES: [1, 2],
      TWO_TO_THREE_LITRES: [2, 3],
      MORE_THAN_3_LITRES: [3, 4]
    };
    const r = ranges[payload.waterIntake] || [1, 2];
    const target = 2.0;

    const hydrationStatus = r[0] >= target
      ? 'AT_OR_ABOVE_ESTIMATE'
      : r[1] < target
        ? 'BELOW_ESTIMATE'
        : 'MAY_BE_BELOW_ESTIMATE';

    const hydrationComparison = hydrationStatus === 'AT_OR_ABOVE_ESTIMATE'
      ? 'Reported range meets or exceeds the general 2.0 L screening baseline.'
      : 'Reported range may sit below the general 2.0 L screening baseline.';

    const sleepLabels = {
      LESS_THAN_5_HOURS: 'Short sleep duration (under 5 hrs)',
      FIVE_TO_SIX_HOURS: 'Slightly below the common 7–9 hr adult range',
      SEVEN_TO_EIGHT_HOURS: 'Within the commonly recommended 7–8 hr adult range',
      MORE_THAN_8_HOURS: 'Longer sleep duration; individual recovery needs vary'
    };

    const estCalories = payload.dailyCalories ?? null;
    const repCalories = payload.dailyCaloriesConsumed ?? null;
    let calorieComparison = 'UNAVAILABLE_NO_TDEE';
    if (estCalories != null) {
      if (repCalories == null) calorieComparison = 'UNAVAILABLE_INTAKE_NOT_REPORTED';
      else if (Math.abs(repCalories - estCalories) <= estCalories * 0.1) calorieComparison = 'CLOSE_TO_ESTIMATE';
      else calorieComparison = repCalories > estCalories ? 'ABOVE_ESTIMATE' : 'BELOW_ESTIMATE';
    }

    const recommendations = [];
    if (hydrationStatus !== 'AT_OR_ABOVE_ESTIMATE') {
      recommendations.push('Keep a water glass or bottle nearby between meals to sip steadily.');
    } else {
      recommendations.push('Nice steady hydration — adjust upward on hot days or workout sessions.');
    }
    if (estCalories == null) {
      recommendations.push('Add sex and typical activity on Page 1 to unlock an estimated daily energy baseline.');
    } else {
      recommendations.push('Compare intake against your estimated baseline as a guide; daily energy needs naturally fluctuate.');
    }
    if (!payload.regularSleepSchedule) {
      recommendations.push('Anchoring a consistent wake time helps regulate appetite cues and daytime energy.');
    } else {
      recommendations.push('A regular sleep schedule supports metabolic and recovery rhythms.');
    }

    return {
      reportedWaterIntake: payload.waterIntake,
      estimatedHydrationRequirementLitres: target,
      hydrationComparison,
      hydrationStatus,
      reportedCalories: repCalories,
      estimatedDailyCalories: estCalories,
      calorieComparison,
      sleepDuration: payload.sleepDuration,
      sleepAssessment: sleepLabels[payload.sleepDuration] || 'Individual sleep needs vary',
      regularSleepSchedule: Boolean(payload.regularSleepSchedule),
      observations: ['Individual hydration, calorie, and sleep needs vary from day to day.'],
      recommendations
    };
  },

  async generateRecommendations(payload) {
    await delay(180);

    const bmiPayload = payload.bmi || {};
    const weightKg = bmiPayload.weightUnit === 'LBS' ? lbsToKg(bmiPayload.weight) : Number(bmiPayload.weight);
    const heightCm = bmiPayload.heightUnit === 'FEET'
      ? feetInchesToCm(Number(bmiPayload.height), Number(bmiPayload.heightInches || 0))
      : Number(bmiPayload.height);
    const heightM = heightCm / 100;
    const bmi = Math.round((weightKg / (heightM * heightM)) * 100) / 100;
    const band = classifyBmi(bmi);
    const age = Number(bmiPayload.age);
    const adult = age >= 20;

    const items = [];
    const add = (id, category, categoryLabel, text, priority, reason) => {
      items.push({ id, category, categoryLabel, text, priority, reason });
    };

    const lifestyle = payload.lifestyle || {};
    const conditions = lifestyle.healthConditions || [];
    if (conditions.includes('DIABETES')) {
      add('MS_DIABETES', 'MEDICAL_SAFETY', 'Medical safety',
        'If you have diabetes, discuss changes to meals, activity, and timing with your care team.',
        'MEDICAL_SAFETY', 'Because you reported diabetes.');
    }
    if (conditions.includes('HEART_DISEASE')) {
      add('MS_HEART_DISEASE', 'MEDICAL_SAFETY', 'Medical safety',
        'If you have heart disease, follow your clinician\'s activity guidance and stop if symptoms occur.',
        'MEDICAL_SAFETY', 'Because you reported heart disease.');
    }

    if (adult) {
      const bmiText = {
        UNDERWEIGHT: 'Your BMI is below the adult healthy range. Focus on regular, nutrient-dense meals and gradual weight gain.',
        NORMAL_WEIGHT: 'Your BMI is within the adult healthy range. Keep balanced meals and regular movement part of your routine.',
        OVERWEIGHT: 'Your BMI is above the adult healthy range. Small, sustainable changes can support gradual improvement.',
        OBESE: 'Your BMI is in the obesity range. Consider a clinician-guided plan and start activity gently.'
      };
      const bmiId = band.key === 'NORMAL_WEIGHT' ? 'BMI_HEALTHY' : `BMI_${band.key}`;
      add(bmiId, 'BMI_GUIDANCE', 'BMI guidance', bmiText[band.key], 'DIRECT',
        `Because your adult BMI is ${bmi.toFixed(2)}, classified as ${band.label.toLowerCase()}.`);
    } else {
      add('BMI_AGE_GATE', 'BMI_GUIDANCE', 'BMI guidance',
        'Adult BMI categories are not applied for people under 20; growth-based assessment is different.',
        'DIRECT', 'Because you are under 20.');
    }

    const nutrition = payload.nutrition || {};
    if (nutrition.waterIntake === 'LESS_THAN_1_LITRE' || nutrition.waterIntake === 'ONE_TO_TWO_LITRES') {
      add('HYDRATION_BELOW_BASELINE', 'HYDRATION', 'Hydration',
        'Your reported water intake may sit below the general 2-litre screening baseline. Keep water available and sip regularly.',
        'DIRECT', 'Because of your reported water intake.');
    } else if (nutrition.waterIntake) {
      add('HYDRATION_MEETS_BASELINE', 'HYDRATION', 'Hydration',
        'Your reported water intake meets the general 2-litre screening baseline.',
        'DIRECT', 'Because of your reported water intake.');
    }

    if (nutrition.sleepDuration === 'LESS_THAN_5_HOURS' || nutrition.sleepDuration === 'FIVE_TO_SIX_HOURS') {
      add('SLEEP_SHORT', 'SLEEP', 'Sleep',
        'Your reported sleep is shorter than the commonly recommended adult range. Protect enough time for sleep.',
        'DIRECT', 'Because of your reported sleep duration.');
    } else if (nutrition.sleepDuration) {
      add('SLEEP_IN_RANGE', 'SLEEP', 'Sleep',
        'Your reported sleep is within the commonly recommended adult range. Keep a consistent schedule.',
        'DIRECT', 'Because of your reported sleep duration.');
    }

    add('NUT_BALANCED', 'NUTRITION', 'Nutrition',
      'Build meals around vegetables, fruit, wholegrains, and a protein source; choose minimally processed foods most often.',
      'GENERAL', 'Because balanced eating is a general foundation.');

    add('GEN_MEDICAL_DISCLAIMER', 'MEDICAL_SAFETY', 'Medical safety',
      'These suggestions are general information, not medical advice. Discuss significant changes with a qualified professional.',
      'GENERAL', 'Standard health-information disclaimer.');

    return {
      status: 'RULE_BASED',
      clusterAssignmentAvailable: false,
      clusterStatus: 'UNAVAILABLE_INCOMPLETE_MODEL_INPUTS',
      clusterNote: 'A K-Means cluster was not assigned because the 21-feature model needs inputs this application does not collect. The recommendations are rule-based.',
      adultBmiCategoriesApplied: adult,
      bmi: { value: bmi, category: adult ? band.key : null, categoryLabel: adult ? band.label : 'Not applied' },
      recommendations: items.slice(0, 5),
      limitations: [
        'K-Means cluster assignment is unavailable because the model inputs are incomplete.',
        'Recommendations are general information, not medical advice.'
      ]
    };
  },

  async assessLifestyle(payload) {
    await delay(280);

    const days = FREQ_DAYS[payload.exerciseFrequency] ?? 0;
    const weekly = Math.round(days * Number(payload.averageExerciseDurationMinutes || 0));
    const goal = 10000;
    const steps = Number(payload.dailySteps || 0);

    const precautions = [];
    const conditionNotes = {
      DIABETES: 'With diabetes, coordinate exercise timing and meal carbohydrates with your care team.',
      HIGH_BLOOD_PRESSURE: 'With high blood pressure, favor steady breathing and check with your clinician before vigorous spikes.',
      HEART_DISEASE: 'With heart disease, follow your cardiologist or clinician’s prescribed intensity limits.',
      THYROID_DISORDERS: 'For thyroid conditions, align pacing and nutrition changes with your healthcare provider.',
      ASTHMA: 'For asthma, warm up gradually and keep your prescribed action plan close at hand.',
      PCOS: 'For PCOS, pair consistent low-impact movement with balanced protein and fiber; consult your clinician.'
    };

    for (const c of payload.healthConditions || []) {
      if (conditionNotes[c]) precautions.push(conditionNotes[c]);
      else if (c === 'OTHER') precautions.push('Discuss any condition-specific precautions with a qualified healthcare professional.');
    }

    for (const a of payload.foodAllergies || []) {
      if (a !== 'NO_KNOWN_FOOD_ALLERGIES') {
        const label = a === 'OTHER' ? (payload.otherFoodAllergy || 'specified allergen') : a.toLowerCase();
        precautions.push(`Avoid ${label} and check ingredient labels for cross-contact.`);
      }
    }

    const dietSet = new Set(payload.dietaryRestrictions || []);
    const allergySet = new Set(payload.foodAllergies || []);
    const foods = ['Colorful leafy greens, seasonal vegetables, and whole grains'];
    foods.push('Lentils, chickpeas, and beans (unless restricted by your allergy profile)');
    if (!dietSet.has('VEGAN') && !dietSet.has('VEGETARIAN') && !allergySet.has('EGGS')) {
      foods.push('Eggs or lean poultry for steady protein');
    }
    if (!dietSet.has('VEGAN') && !dietSet.has('DAIRY_FREE') && !dietSet.has('LACTOSE_FREE') && !allergySet.has('MILK')) {
      foods.push('Plain yogurt or fermented dairy');
    } else {
      foods.push('Calcium-fortified oat, almond, or soy alternatives (allergy-checked)');
    }

    return {
      physicalActivity: payload.physicalActivity,
      exerciseFrequency: payload.exerciseFrequency,
      weeklyExerciseDurationMinutes: weekly,
      exerciseType: payload.exerciseType,
      averageDailySteps: steps,
      illustrativeStepGoal: goal,
      stepGoalProgressPercent: Math.min(100, Math.round((steps * 1000) / goal) / 10),
      activityOverview: 'Illustrative 10,000-step benchmark; adjust comfortably for your routine.',
      movementSuggestions: steps < 8000
        ? 'Short 10-minute post-meal walks are a gentle way to raise daily step counts.'
        : 'Great daily movement baseline — balance brisk steps with mobility and recovery days.',
      healthConditions: payload.healthConditions,
      dietaryRestrictions: payload.dietaryRestrictions,
      foodAllergies: payload.foodAllergies,
      otherHealthCondition: payload.otherHealthCondition || null,
      otherDietaryRestriction: payload.otherDietaryRestriction || null,
      otherFoodAllergy: payload.otherFoodAllergy || null,
      precautions,
      suitableFoodGuidance: foods,
      activitySuggestions: weekly >= 150
        ? 'Your weekly active minutes meet the widely cited 150-minute adult movement guideline.'
        : 'General adult guidance suggests building gradually toward ~150 minutes of weekly movement.'
    };
  }
};
