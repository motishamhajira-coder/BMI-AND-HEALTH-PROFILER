/**
 * NutriPlate — lifestyle.js
 * 4-Course Lifestyle Assessment flow inside the flipping menu card.
 */

import { flipMenuCard } from './menuCard.js';
import { validateDailySteps } from './validation.js';

export const LIFESTYLE_CATALOG = {
  activityLevel: [
    { value: 'SEDENTARY', label: 'Sedentary' },
    { value: 'LIGHT', label: 'Light' },
    { value: 'MODERATE', label: 'Moderate' },
    { value: 'ACTIVE', label: 'Active' },
    { value: 'VERY_ACTIVE', label: 'Very Active' }
  ],
  exerciseFrequency: [
    { value: 'NEVER', label: 'Never' },
    { value: 'ONE_TO_TWO_DAYS', label: '1–2 days' },
    { value: 'THREE_TO_FOUR_DAYS', label: '3–4 days' },
    { value: 'FIVE_TO_SIX_DAYS', label: '5–6 days' },
    { value: 'DAILY', label: 'Daily' }
  ],
  exerciseTypes: [
    { value: 'WALKING', label: 'Walking' },
    { value: 'RUNNING', label: 'Running' },
    { value: 'GYM', label: 'Gym' },
    { value: 'YOGA', label: 'Yoga' },
    { value: 'CYCLING', label: 'Cycling' },
    { value: 'SPORTS', label: 'Sports' },
    { value: 'OTHER', label: 'Other' }
  ],
  stepQuickPicks: [
    { value: 2000, label: '2k' },
    { value: 5000, label: '5k' },
    { value: 8000, label: '8k' },
    { value: 10000, label: '10k' },
    { value: 12000, label: '12k+' }
  ],
  conditions: [
    { value: 'DIABETES', label: 'Diabetes' },
    { value: 'HIGH_BLOOD_PRESSURE', label: 'High blood pressure' },
    { value: 'HEART_DISEASE', label: 'Heart disease' },
    { value: 'THYROID_DISORDERS', label: 'Thyroid disorders' },
    { value: 'ASTHMA', label: 'Asthma' },
    { value: 'PCOS', label: 'PCOS' },
    { value: 'OTHER', label: 'Other' },
    { value: 'NO_KNOWN_HEALTH_CONDITIONS', label: 'No known health conditions', exclusive: true }
  ],
  diet: [
    { value: 'VEGETARIAN', label: 'Vegetarian' },
    { value: 'VEGAN', label: 'Vegan' },
    { value: 'EGGETARIAN', label: 'Eggetarian' },
    { value: 'GLUTEN_FREE', label: 'Gluten-free' },
    { value: 'LACTOSE_FREE', label: 'Lactose-free' },
    { value: 'DAIRY_FREE', label: 'Dairy-free' },
    { value: 'NO_SPECIFIC_RESTRICTIONS', label: 'No specific restrictions', exclusive: true },
    { value: 'OTHER', label: 'Other' }
  ],
  allergy: [
    { value: 'NUTS', label: 'Nuts' },
    { value: 'MILK', label: 'Milk' },
    { value: 'EGGS', label: 'Eggs' },
    { value: 'SOY', label: 'Soy' },
    { value: 'SEAFOOD', label: 'Seafood' },
    { value: 'WHEAT', label: 'Wheat' },
    { value: 'OTHER', label: 'Other' },
    { value: 'NO_KNOWN_FOOD_ALLERGIES', label: 'No known food allergies', exclusive: true }
  ]
};

function toggleExclusiveSelection(currentList, value, exclusiveValue) {
  if (value === exclusiveValue) {
    return currentList.includes(exclusiveValue) ? [] : [exclusiveValue];
  }
  const withoutExclusive = currentList.filter((v) => v !== exclusiveValue);
  if (withoutExclusive.includes(value)) {
    return withoutExclusive.filter((v) => v !== value);
  }
  return [...withoutExclusive, value];
}

export function initLifestyleFlow({ state, saveState, onBackToResults, onSubmitLifestyle, announce }) {
  const card = document.getElementById('lifestyle-card');
  const curl = document.getElementById('lifestyle-curl-shadow');
  const inner = document.getElementById('lifestyle-card-inner');
  const dots = document.querySelectorAll('#lifestyle-dots .course-dot');
  const stepLabel = document.getElementById('lifestyle-step-label');
  const courses = document.querySelectorAll('.lifestyle-course');

  const btnBack = document.getElementById('btn-life-back');
  const btnReset = document.getElementById('btn-life-reset');
  const btnNext = document.getElementById('btn-life-next');

  const sliderDuration = document.getElementById('input-life-duration');
  const labelDurationVal = document.getElementById('label-life-duration-val');
  const wrapOtherEx = document.getElementById('wrap-other-extype');
  const inOtherEx = document.getElementById('input-other-extype');

  const inSteps = document.getElementById('input-life-steps');
  const boxSteps = document.getElementById('box-life-steps');
  const errSteps = document.getElementById('err-life-steps');

  const wrapOtherCond = document.getElementById('wrap-other-condition');
  const inOtherCond = document.getElementById('input-other-condition');
  const wrapOtherDiet = document.getElementById('wrap-other-diet');
  const inOtherDiet = document.getElementById('input-other-diet');
  const wrapOtherAllergy = document.getElementById('wrap-other-allergy');
  const inOtherAllergy = document.getElementById('input-other-allergy');

  let currentCourse = 1;
  let stepsTouched = false;

  function renderSingleChips(containerId, items, selectedVal, onPick) {
    const host = document.getElementById(containerId);
    host.innerHTML = '';
    items.forEach((item) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip-btn';
      btn.setAttribute('role', 'radio');
      btn.setAttribute('aria-checked', String(selectedVal === item.value));
      btn.innerHTML = `<span>${item.label}</span>`;
      btn.addEventListener('click', () => onPick(item.value));
      host.appendChild(btn);
    });
  }

  function renderMultiChips(containerId, items, selectedArr, onToggle) {
    const host = document.getElementById(containerId);
    host.innerHTML = '';
    items.forEach((item) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip-btn';
      btn.setAttribute('aria-pressed', String(selectedArr.includes(item.value)));
      btn.innerHTML = `<span>${item.label}</span>`;
      btn.addEventListener('click', () => onToggle(item.value));
      host.appendChild(btn);
    });
  }

  function isCourseValid(courseNum) {
    const l = state.lifestyle;
    if (courseNum === 1) {
      return Boolean(l.activityLevel && l.exerciseFrequency && l.exerciseTypes.length > 0);
    }
    if (courseNum === 2) {
      return validateDailySteps(l.dailySteps).valid;
    }
    if (courseNum === 3) {
      return l.conditions.length > 0;
    }
    if (courseNum === 4) {
      return l.dietaryRestrictions.length > 0 && l.allergies.length > 0;
    }
    return false;
  }

  function refreshUI() {
    const l = state.lifestyle;

    // Course 1
    renderSingleChips('chips-life-activity', LIFESTYLE_CATALOG.activityLevel, l.activityLevel, (val) => {
      l.activityLevel = val;
      saveState();
      refreshUI();
    });

    renderSingleChips('chips-life-freq', LIFESTYLE_CATALOG.exerciseFrequency, l.exerciseFrequency, (val) => {
      l.exerciseFrequency = val;
      saveState();
      refreshUI();
    });

    sliderDuration.value = String(l.exerciseDurationMin ?? 30);
    labelDurationVal.textContent = `${l.exerciseDurationMin ?? 30} min`;

    renderMultiChips('chips-life-extype', LIFESTYLE_CATALOG.exerciseTypes, l.exerciseTypes, (val) => {
      if (l.exerciseTypes.includes(val)) {
        l.exerciseTypes = l.exerciseTypes.filter((v) => v !== val);
      } else {
        l.exerciseTypes = [...l.exerciseTypes, val];
      }
      saveState();
      refreshUI();
    });
    wrapOtherEx.hidden = !l.exerciseTypes.includes('OTHER');
    inOtherEx.value = l.otherExerciseType || '';

    // Course 2
    inSteps.value = l.dailySteps ?? '';
    const stepsCheck = validateDailySteps(l.dailySteps);
    const showStepErr = stepsTouched && !stepsCheck.valid;
    errSteps.textContent = showStepErr ? stepsCheck.message : '';
    boxSteps.classList.toggle('is-invalid', showStepErr);

    const stepHost = document.getElementById('chips-life-steps');
    stepHost.innerHTML = '';
    LIFESTYLE_CATALOG.stepQuickPicks.forEach((pick) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip-btn';
      btn.setAttribute('aria-pressed', String(Number(l.dailySteps) === pick.value));
      btn.textContent = pick.label;
      btn.addEventListener('click', () => {
        l.dailySteps = String(pick.value);
        stepsTouched = true;
        saveState();
        refreshUI();
      });
      stepHost.appendChild(btn);
    });

    // Course 3
    renderMultiChips('chips-life-conditions', LIFESTYLE_CATALOG.conditions, l.conditions, (val) => {
      l.conditions = toggleExclusiveSelection(l.conditions, val, 'NO_KNOWN_HEALTH_CONDITIONS');
      saveState();
      refreshUI();
    });
    wrapOtherCond.hidden = !l.conditions.includes('OTHER');
    inOtherCond.value = l.otherCondition || '';

    // Course 4
    renderMultiChips('chips-life-diet', LIFESTYLE_CATALOG.diet, l.dietaryRestrictions, (val) => {
      l.dietaryRestrictions = toggleExclusiveSelection(l.dietaryRestrictions, val, 'NO_SPECIFIC_RESTRICTIONS');
      saveState();
      refreshUI();
    });
    wrapOtherDiet.hidden = !l.dietaryRestrictions.includes('OTHER');
    inOtherDiet.value = l.otherDiet || '';

    renderMultiChips('chips-life-allergy', LIFESTYLE_CATALOG.allergy, l.allergies, (val) => {
      l.allergies = toggleExclusiveSelection(l.allergies, val, 'NO_KNOWN_FOOD_ALLERGIES');
      saveState();
      refreshUI();
    });
    wrapOtherAllergy.hidden = !l.allergies.includes('OTHER');
    inOtherAllergy.value = l.otherAllergy || '';

    // Progress dots & footer labels
    dots.forEach((dot, idx) => {
      const stepNum = idx + 1;
      dot.classList.toggle('is-current', stepNum === currentCourse);
      dot.classList.toggle('is-done', stepNum < currentCourse);
    });
    stepLabel.textContent = `Course ${currentCourse} of 4`;

    courses.forEach((c) => {
      c.hidden = Number(c.dataset.course) !== currentCourse;
    });

    btnBack.textContent = currentCourse === 1 ? '← Back to Results' : '← Back';
    btnNext.textContent = currentCourse === 4 ? 'Save & View Results' : 'Next →';
    btnNext.disabled = !isCourseValid(currentCourse);
  }

  sliderDuration.addEventListener('input', () => {
    state.lifestyle.exerciseDurationMin = Number(sliderDuration.value);
    labelDurationVal.textContent = `${sliderDuration.value} min`;
    saveState();
  });

  inOtherEx.addEventListener('input', () => {
    state.lifestyle.otherExerciseType = inOtherEx.value;
    saveState();
  });

  inSteps.addEventListener('input', () => {
    state.lifestyle.dailySteps = inSteps.value;
    saveState();
    refreshUI();
  });
  inSteps.addEventListener('blur', () => {
    stepsTouched = true;
    refreshUI();
  });

  inOtherCond.addEventListener('input', () => {
    state.lifestyle.otherCondition = inOtherCond.value;
    saveState();
  });
  inOtherDiet.addEventListener('input', () => {
    state.lifestyle.otherDiet = inOtherDiet.value;
    saveState();
  });
  inOtherAllergy.addEventListener('input', () => {
    state.lifestyle.otherAllergy = inOtherAllergy.value;
    saveState();
  });

  async function goToCourse(nextCourse, direction) {
    await flipMenuCard({
      cardEl: card,
      curlEl: curl,
      direction,
      onMidFlip: () => {
        currentCourse = nextCourse;
        refreshUI();
      }
    });
  }

  btnBack.addEventListener('click', () => {
    if (currentCourse === 1) {
      onBackToResults();
    } else {
      goToCourse(currentCourse - 1, 'backward');
    }
  });

  btnReset.addEventListener('click', () => {
    inner.classList.remove('is-wiping');
    void inner.offsetWidth;
    inner.classList.add('is-wiping');

    const l = state.lifestyle;
    if (currentCourse === 1) {
      l.activityLevel = '';
      l.exerciseFrequency = '';
      l.exerciseDurationMin = 30;
      l.exerciseTypes = [];
      l.otherExerciseType = '';
    } else if (currentCourse === 2) {
      l.dailySteps = '';
      stepsTouched = false;
    } else if (currentCourse === 3) {
      l.conditions = [];
      l.otherCondition = '';
    } else if (currentCourse === 4) {
      l.dietaryRestrictions = [];
      l.otherDiet = '';
      l.allergies = [];
      l.otherAllergy = '';
    }
    saveState();
    refreshUI();
    if (announce) announce(`Course ${currentCourse} cleared.`);
  });

  btnNext.addEventListener('click', () => {
    if (btnNext.disabled) return;
    if (currentCourse < 4) {
      goToCourse(currentCourse + 1, 'forward');
    } else {
      onSubmitLifestyle();
    }
  });

  return {
    openAtCourse: (courseNum = 1) => {
      currentCourse = courseNum;
      stepsTouched = false;
      refreshUI();
    },
    refreshUI
  };
}
