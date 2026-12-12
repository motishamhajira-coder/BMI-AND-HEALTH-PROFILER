/**
 * NutriPlate — validation.js
 * Pure validation rules, unit conversions, live BMI preview, and score normalization.
 */

export const LIMITS = {
  AGE_MIN: 2,
  AGE_MAX: 120,
  WEIGHT_KG_MIN: 2,
  WEIGHT_KG_MAX: 350,
  HEIGHT_CM_MIN: 50,
  HEIGHT_CM_MAX: 272,
  STEPS_MIN: 0,
  STEPS_MAX: 60000
};

export const BMI_BANDS = [
  { key: 'UNDERWEIGHT', label: 'Underweight', color: '#4A90D9', min: 0, max: 18.5 },
  { key: 'NORMAL_WEIGHT', label: 'Normal weight', color: '#4CAF50', min: 18.5, max: 25 },
  { key: 'OVERWEIGHT', label: 'Overweight', color: '#F5A623', min: 25, max: 30 },
  { key: 'OBESE', label: 'Obese', color: '#E0533D', min: 30, max: 60 }
];

export function kgToLbs(kg) {
  return kg * 2.2046226218;
}

export function lbsToKg(lbs) {
  return lbs / 2.2046226218;
}

export function cmToFeetInches(cm) {
  const totalInches = cm / 2.54;
  let feet = Math.floor(totalInches / 12);
  let inches = Math.round((totalInches - feet * 12) * 10) / 10;
  if (inches >= 12) {
    feet += 1;
    inches = 0;
  }
  return { feet, inches };
}

export function feetInchesToCm(feet, inches = 0) {
  const totalInches = feet * 12 + inches;
  return totalInches * 2.54;
}

function parseStrictNumber(raw) {
  if (raw === null || raw === undefined) return NaN;
  const trimmed = String(raw).trim();
  if (!trimmed) return NaN;
  const num = Number(trimmed);
  return Number.isFinite(num) ? num : NaN;
}

export function validateAge(raw) {
  const str = String(raw ?? '').trim();
  if (!str) return { valid: false, message: 'Please enter your age.' };
  const val = parseStrictNumber(str);
  if (Number.isNaN(val) || !Number.isInteger(val)) {
    return { valid: false, message: 'Age should be a whole number.' };
  }
  if (val < LIMITS.AGE_MIN || val > LIMITS.AGE_MAX) {
    return { valid: false, message: `Please enter an age between ${LIMITS.AGE_MIN} and ${LIMITS.AGE_MAX}.` };
  }
  return { valid: true, value: val, message: '' };
}

export function validateWeight(raw, unit = 'KG') {
  const str = String(raw ?? '').trim();
  if (!str) return { valid: false, message: 'Please enter your weight.' };
  const val = parseStrictNumber(str);
  if (Number.isNaN(val) || val <= 0) {
    return { valid: false, message: 'Weight must be a positive number.' };
  }
  const kg = unit === 'LBS' ? lbsToKg(val) : val;
  if (kg < LIMITS.WEIGHT_KG_MIN || kg > LIMITS.WEIGHT_KG_MAX) {
    if (unit === 'LBS') {
      const minLbs = Math.ceil(kgToLbs(LIMITS.WEIGHT_KG_MIN));
      const maxLbs = Math.floor(kgToLbs(LIMITS.WEIGHT_KG_MAX));
      return { valid: false, message: `Weight should be between ${minLbs} and ${maxLbs} lbs.` };
    }
    return { valid: false, message: `Weight should be between ${LIMITS.WEIGHT_KG_MIN} and ${LIMITS.WEIGHT_KG_MAX} kg.` };
  }
  return { valid: true, value: val, kg, message: '' };
}

export function validateHeight({ unit = 'CM', cmRaw = '', feetRaw = '', inchesRaw = '' }) {
  if (unit === 'FEET') {
    const fStr = String(feetRaw ?? '').trim();
    const iStr = String(inchesRaw ?? '').trim();
    if (!fStr && !iStr) {
      return { valid: false, message: 'Please enter your height in feet and inches.' };
    }
    const feet = parseStrictNumber(fStr);
    const inches = iStr === '' ? 0 : parseStrictNumber(iStr);
    if (Number.isNaN(feet) || feet < 0 || !Number.isInteger(feet)) {
      return { valid: false, message: 'Feet should be a whole number (0 or more).' };
    }
    if (Number.isNaN(inches) || inches < 0 || inches >= 12) {
      return { valid: false, message: 'Inches should be between 0 and 11.9.' };
    }
    const cm = feetInchesToCm(feet, inches);
    if (cm < LIMITS.HEIGHT_CM_MIN || cm > LIMITS.HEIGHT_CM_MAX) {
      return { valid: false, message: 'Height must be between 1 ft 8 in and 8 ft 11 in.' };
    }
    return { valid: true, feet, inches, cm, message: '' };
  }

  const cStr = String(cmRaw ?? '').trim();
  if (!cStr) return { valid: false, message: 'Please enter your height in cm.' };
  const cm = parseStrictNumber(cStr);
  if (Number.isNaN(cm) || cm <= 0) {
    return { valid: false, message: 'Height must be a positive number.' };
  }
  if (cm < LIMITS.HEIGHT_CM_MIN || cm > LIMITS.HEIGHT_CM_MAX) {
    return { valid: false, message: `Height should be between ${LIMITS.HEIGHT_CM_MIN} and ${LIMITS.HEIGHT_CM_MAX} cm.` };
  }
  return { valid: true, cm, message: '' };
}

export function estimateBmi(weightKg, heightCm) {
  if (!Number.isFinite(weightKg) || !Number.isFinite(heightCm) || heightCm <= 0) return null;
  const hM = heightCm / 100;
  return Math.round((weightKg / (hM * hM)) * 10) / 10;
}

export function classifyBmi(bmi) {
  if (bmi < 18.5) return BMI_BANDS[0];
  if (bmi < 25) return BMI_BANDS[1];
  if (bmi < 30) return BMI_BANDS[2];
  return BMI_BANDS[3];
}

export function validateDailySteps(raw) {
  const str = String(raw ?? '').trim();
  if (!str) return { valid: false, message: 'Please enter your estimated daily steps.' };
  const val = parseStrictNumber(str);
  if (Number.isNaN(val) || !Number.isInteger(val) || val < LIMITS.STEPS_MIN || val > LIMITS.STEPS_MAX) {
    return { valid: false, message: `Steps should be a whole number between 0 and ${LIMITS.STEPS_MAX.toLocaleString()}.` };
  }
  return { valid: true, value: val, message: '' };
}

/**
 * Derives 0–100 radar health scores when backend does not supply an explicit `scores` map.
 */
export function computeHealthScores({ bmiRes, nutritionRes, lifestyleRes }) {
  const bmi = Number(bmiRes?.bmi ?? 22);
  let bmiScore = 95;
  if (bmi < 18.5) bmiScore = Math.max(45, Math.round(92 - (18.5 - bmi) * 8));
  else if (bmi <= 24.9) bmiScore = Math.round(96 - Math.abs(bmi - 21.7) * 2.5);
  else if (bmi < 30) bmiScore = Math.max(50, Math.round(85 - (bmi - 24.9) * 6));
  else bmiScore = Math.max(30, Math.round(55 - (bmi - 30) * 3.5));

  const hydMap = {
    LESS_THAN_1_LITRE: 35,
    ONE_TO_TWO_LITRES: 68,
    TWO_TO_THREE_LITRES: 92,
    MORE_THAN_3_LITRES: 95
  };
  const hydrationScore = hydMap[nutritionRes?.reportedWaterIntake] ?? 65;

  const sleepMap = {
    LESS_THAN_5_HOURS: 38,
    FIVE_TO_SIX_HOURS: 64,
    SEVEN_TO_EIGHT_HOURS: 92,
    MORE_THAN_8_HOURS: 84
  };
  const baseSleep = sleepMap[nutritionRes?.sleepDuration] ?? 70;
  const sleepScore = Math.max(25, Math.min(100, baseSleep + (nutritionRes?.regularSleepSchedule ? 6 : -10)));

  const calMap = {
    CLOSE_TO_ESTIMATE: 92,
    BELOW_ESTIMATE: 72,
    ABOVE_ESTIMATE: 70,
    UNAVAILABLE_NO_TDEE: nutritionRes?.reportedCalories ? 76 : 62,
    UNAVAILABLE_INTAKE_NOT_REPORTED: 65
  };
  const nutritionScore = calMap[nutritionRes?.calorieComparison] ?? 72;

  const result = {
    bmi: bmiScore,
    hydration: hydrationScore,
    sleep: sleepScore,
    nutrition: nutritionScore
  };

  if (lifestyleRes) {
    const weeklyMin = Number(lifestyleRes.weeklyExerciseDurationMinutes ?? 0);
    const stepsPct = Number(lifestyleRes.stepGoalProgressPercent ?? 0);
    const weeklyScore = Math.min(100, Math.round((weeklyMin / 150) * 85));
    result.activity = Math.max(25, Math.min(100, Math.round(weeklyScore * 0.55 + stepsPct * 0.45)));
  }

  return result;
}
