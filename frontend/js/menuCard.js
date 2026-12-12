/**
 * NutriPlate — menuCard.js
 * Screens 2 & 3: Restaurant Menu Card (Body Details + Daily Habits) & 3D Page Flip.
 */

import {
  cmToFeetInches,
  estimateBmi,
  feetInchesToCm,
  kgToLbs,
  lbsToKg,
  validateAge,
  validateHeight,
  validateWeight
} from './validation.js';
import { prefersReducedMotion } from './intro.js';

export const MENU_CATALOG = {
  sex: [
    { value: 'FEMALE', label: 'Female' },
    { value: 'MALE', label: 'Male' }
  ],
  activityLevel: [
    { value: 'SEDENTARY', label: 'Sedentary', sub: 'Desk & light daily routine' },
    { value: 'LIGHTLY_ACTIVE', label: 'Lightly Active', sub: '1–3 days / week' },
    { value: 'MODERATELY_ACTIVE', label: 'Moderately Active', sub: '3–5 days / week' },
    { value: 'VERY_ACTIVE', label: 'Very Active', sub: '6–7 days / week' },
    { value: 'EXTRA_ACTIVE', label: 'Extra Active', sub: 'Physical work / intense' }
  ],
  water: [
    { value: 'LESS_THAN_1_LITRE', label: 'Less than 1 litre', level: 0.22 },
    { value: 'ONE_TO_TWO_LITRES', label: '1–2 litres', level: 0.5 },
    { value: 'TWO_TO_THREE_LITRES', label: '2–3 litres', level: 0.78 },
    { value: 'MORE_THAN_3_LITRES', label: 'More than 3 litres', level: 0.96 }
  ],
  calories: [
    { value: 'UNDER_1200', label: 'Under 1,200 kcal', sub: 'Light intake' },
    { value: 'C1200_1800', label: '1,200–1,800 kcal', sub: 'Moderate-light' },
    { value: 'C1800_2400', label: '1,800–2,400 kcal', sub: 'Typical range' },
    { value: 'C2400_3000', label: '2,400–3,000 kcal', sub: 'Higher energy' },
    { value: 'OVER_3000', label: 'Over 3,000 kcal', sub: 'Very high energy' },
    { value: 'NOT_SURE', label: 'Not sure', sub: 'Skip comparison' }
  ],
  sleep: [
    { value: 'LESS_THAN_5_HOURS', label: 'Less than 5 hrs', phase: 1 },
    { value: 'FIVE_TO_SIX_HOURS', label: '5–6 hrs', phase: 2 },
    { value: 'SEVEN_TO_EIGHT_HOURS', label: '7–8 hrs', phase: 3 },
    { value: 'MORE_THAN_8_HOURS', label: 'More than 8 hrs', phase: 4 }
  ],
  sleepSchedule: [
    { value: 'REGULAR', label: 'Regular schedule', sub: 'Consistent sleep & wake' },
    { value: 'IRREGULAR', label: 'Irregular schedule', sub: 'Varies day to day' }
  ]
};

function renderWaterGlassSvg(fillRatio = 0.25) {
  const height = Math.round(fillRatio * 20);
  const y = 26 - height;
  return `
    <svg width="26" height="28" viewBox="0 0 28 30" fill="none" aria-hidden="true">
      <clipPath id="glass-clip">
        <path d="M6 5h16l-2 21H8L6 5z"/>
      </clipPath>
      <rect x="5" y="${y}" width="18" height="${height + 2}" fill="#4A90D9" opacity="0.65" clip-path="url(#glass-clip)"/>
      <path d="M6 5h16l-2 21H8L6 5z" stroke="#2F4A3A" stroke-width="1.8" stroke-linejoin="round"/>
    </svg>
  `;
}

function renderMoonPhaseSvg(phase = 2) {
  const paths = {
    1: '<path d="M16 4a8.5 8.5 0 1 0 4 15.9A6.8 6.8 0 0 1 16 4z" fill="#2F4A3A"/>',
    2: '<path d="M14 4a9 9 0 1 0 0 18 6 9 0 0 1 0-18z" fill="#2F4A3A"/><circle cx="14" cy="13" r="9" stroke="#2F4A3A" stroke-width="1.5"/>',
    3: '<circle cx="14" cy="13" r="8.5" fill="#F2795B" fill-opacity="0.25" stroke="#2F4A3A" stroke-width="1.8"/><path d="M14 4.5a8.5 8.5 0 0 1 0 17z" fill="#2F4A3A"/>',
    4: '<circle cx="14" cy="13" r="8.5" fill="#F2795B" fill-opacity="0.35" stroke="#2F4A3A" stroke-width="1.8"/>'
  };
  return `<svg width="28" height="26" viewBox="0 0 28 26" fill="none" aria-hidden="true">${paths[phase] || paths[2]}</svg>`;
}

function renderChipIcon(kind) {
  const icons = {
    water: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M12 3s6 7 6 11a6 6 0 1 1-12 0c0-4 6-11 6-11z"/></svg>',
    food: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M4 12h16M6 12a6 6 0 0 0 12 0"/></svg>',
    moon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M20 12.8A8.5 8.5 0 1 1 11.2 4a6.5 6.5 0 0 0 8.8 8.8z"/></svg>',
    clock: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    leaf: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M5 19C5 10 10 5 19 5c0 9-5 14-14 14z"/></svg>'
  };
  return icons[kind] || icons.leaf;
}

/**
 * Plays 3D page flip animation on a menu card container.
 * Uses lighter left-edge pivot on mobile, full center rotateY on tablet/desktop,
 * and a clean crossfade under prefers-reduced-motion.
 */
export function flipMenuCard({ cardEl, curlEl, direction = 'forward', onMidFlip }) {
  return new Promise((resolve) => {
    if (prefersReducedMotion() || !window.gsap) {
      if (onMidFlip) onMidFlip();
      if (window.gsap) {
        window.gsap.fromTo(cardEl, { opacity: 0.25 }, { opacity: 1, duration: 0.25, onComplete: resolve });
      } else {
        resolve();
      }
      return;
    }

    const gsap = window.gsap;
    const isMobile = window.innerWidth < 768;
    const outAngle = direction === 'forward' ? (isMobile ? -55 : -90) : (isMobile ? 55 : 90);
    const inAngle = -outAngle;

    cardEl.classList.add('is-flipping');
    gsap.set(cardEl, {
      transformOrigin: isMobile ? 'left center' : 'center center',
      transformPerspective: 1500
    });

    const tl = gsap.timeline({
      onComplete: () => {
        cardEl.classList.remove('is-flipping');
        gsap.set(cardEl, { clearProps: 'transform,transformOrigin' });
        if (curlEl) gsap.set(curlEl, { opacity: 0 });
        resolve();
      }
    });

    tl.to(cardEl, {
      rotationY: outAngle,
      scale: isMobile ? 0.98 : 0.96,
      duration: 0.38,
      ease: 'power2.in'
    })
      .to(curlEl, { opacity: isMobile ? 0.55 : 0.9, duration: 0.38 }, 0)
      .add(() => {
        if (onMidFlip) onMidFlip();
        gsap.set(cardEl, { rotationY: inAngle });
      })
      .to(cardEl, {
        rotationY: 0,
        scale: 1,
        duration: 0.42,
        ease: 'power2.out'
      })
      .to(curlEl, { opacity: 0, duration: 0.42 }, '<');
  });
}

export function initMenuCard({ state, saveState, onCalculate, announce }) {
  const card = document.getElementById('menu-card');
  const curl = document.getElementById('menu-curl-shadow');
  const page1El = document.getElementById('menu-page-1');
  const page2El = document.getElementById('menu-page-2');

  // Page 1 elements
  const form1 = document.getElementById('form-page-1');
  const inWeight = document.getElementById('input-weight');
  const inHeightCm = document.getElementById('input-height-cm');
  const inHeightFt = document.getElementById('input-height-ft');
  const inHeightIn = document.getElementById('input-height-in');
  const inAge = document.getElementById('input-age');
  const boxWeight = document.getElementById('box-weight');
  const boxHeightCm = document.getElementById('box-height-cm');
  const boxHeightFtWrap = document.getElementById('box-height-ft-wrap');
  const boxHeightFt = document.getElementById('box-height-ft');
  const boxHeightIn = document.getElementById('box-height-in');
  const boxAge = document.getElementById('box-age');
  const unitTagWeight = document.getElementById('unit-tag-weight');
  const errWeight = document.getElementById('err-weight');
  const errHeight = document.getElementById('err-height');
  const errAge = document.getElementById('err-age');
  const btnNext1 = document.getElementById('btn-next-page-1');
  const btnReset1 = document.getElementById('btn-reset-page-1');
  const liveBmiBadge = document.getElementById('live-bmi-badge');
  const liveBmiVal = document.getElementById('live-bmi-value');

  // Page 2 elements
  const form2 = document.getElementById('form-page-2');
  const visualGlass = document.getElementById('visual-water-glass');
  const visualMoon = document.getElementById('visual-sleep-moon');
  const btnBack2 = document.getElementById('btn-back-page-2');
  const btnReset2 = document.getElementById('btn-reset-page-2');
  const btnCalc = document.getElementById('btn-calculate');

  const touched = { weight: false, height: false, age: false };
  let wasPage1Valid = false;
  let wasPage2Valid = false;

  function renderChips(containerId, items, { selected, iconKind, onSelect }) {
    const host = document.getElementById(containerId);
    host.innerHTML = '';
    items.forEach((item) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip-btn';
      btn.setAttribute('role', 'radio');
      const isSelected = selected === item.value;
      btn.setAttribute('aria-checked', String(isSelected));
      btn.innerHTML = `
        <span class="chip-icon" aria-hidden="true">${renderChipIcon(iconKind)}</span>
        <span class="chip-text">
          <span>${item.label}</span>
          ${item.sub ? `<span class="chip-sub">${item.sub}</span>` : ''}
        </span>
      `;
      btn.addEventListener('click', () => onSelect(item.value));
      host.appendChild(btn);
    });
  }

  function syncUnitUI() {
    const wUnit = state.page1.weightUnit;
    unitTagWeight.textContent = wUnit === 'LBS' ? 'lbs' : 'kg';
    inWeight.placeholder = wUnit === 'LBS' ? '154' : '70';
    document.querySelectorAll('#toggle-weight-unit .seg-btn').forEach((btn) => {
      btn.setAttribute('aria-checked', String(btn.dataset.unit === wUnit));
    });

    const hUnit = state.page1.heightUnit;
    const isFeet = hUnit === 'FEET';
    boxHeightCm.hidden = isFeet;
    boxHeightFtWrap.hidden = !isFeet;
    document.getElementById('label-height').setAttribute('for', isFeet ? 'input-height-ft' : 'input-height-cm');
    document.querySelectorAll('#toggle-height-unit .seg-btn').forEach((btn) => {
      btn.setAttribute('aria-checked', String(btn.dataset.unit === hUnit));
    });
  }

  function refreshPage1({ showErrors = false } = {}) {
    const wRes = validateWeight(state.page1.weight, state.page1.weightUnit);
    const hRes = validateHeight({
      unit: state.page1.heightUnit,
      cmRaw: state.page1.heightCm,
      feetRaw: state.page1.heightFt,
      inchesRaw: state.page1.heightIn
    });
    const aRes = validateAge(state.page1.age);

    const showW = (touched.weight || showErrors) && !wRes.valid;
    const showH = (touched.height || showErrors) && !hRes.valid;
    const showA = (touched.age || showErrors) && !aRes.valid;

    errWeight.textContent = showW ? wRes.message : '';
    errHeight.textContent = showH ? hRes.message : '';
    errAge.textContent = showA ? aRes.message : '';

    boxWeight.classList.toggle('is-invalid', showW);
    boxHeightCm.classList.toggle('is-invalid', showH && state.page1.heightUnit === 'CM');
    boxHeightFt.classList.toggle('is-invalid', showH && state.page1.heightUnit === 'FEET');
    boxHeightIn.classList.toggle('is-invalid', showH && state.page1.heightUnit === 'FEET');
    boxAge.classList.toggle('is-invalid', showA);

    const allValid = wRes.valid && hRes.valid && aRes.valid;
    btnNext1.disabled = !allValid;
    if (allValid && !wasPage1Valid) {
      btnNext1.classList.remove('is-ready-pulse');
      void btnNext1.offsetWidth;
      btnNext1.classList.add('is-ready-pulse');
    }
    wasPage1Valid = allValid;

    if (allValid) {
      const est = estimateBmi(wRes.kg, hRes.cm);
      if (est != null) {
        liveBmiVal.textContent = est.toFixed(1);
        liveBmiBadge.hidden = false;
      }
    } else {
      liveBmiBadge.hidden = true;
    }

    return allValid;
  }

  function refreshPage2() {
    const waterChoice = MENU_CATALOG.water.find((w) => w.value === state.page2.waterIntake);
    visualGlass.innerHTML = renderWaterGlassSvg(waterChoice ? waterChoice.level : 0.12);

    const sleepChoice = MENU_CATALOG.sleep.find((s) => s.value === state.page2.sleepHours);
    visualMoon.innerHTML = renderMoonPhaseSvg(sleepChoice ? sleepChoice.phase : 2);

    renderChips('chips-water', MENU_CATALOG.water, {
      selected: state.page2.waterIntake,
      iconKind: 'water',
      onSelect: (val) => {
        state.page2.waterIntake = val;
        saveState();
        refreshPage2();
      }
    });

    renderChips('chips-calories', MENU_CATALOG.calories, {
      selected: state.page2.calorieIntake,
      iconKind: 'food',
      onSelect: (val) => {
        state.page2.calorieIntake = val;
        saveState();
        refreshPage2();
      }
    });

    renderChips('chips-sleep', MENU_CATALOG.sleep, {
      selected: state.page2.sleepHours,
      iconKind: 'moon',
      onSelect: (val) => {
        state.page2.sleepHours = val;
        saveState();
        refreshPage2();
      }
    });

    renderChips('chips-sleep-schedule', MENU_CATALOG.sleepSchedule, {
      selected: state.page2.sleepSchedule,
      iconKind: 'clock',
      onSelect: (val) => {
        state.page2.sleepSchedule = val;
        saveState();
        refreshPage2();
      }
    });

    const complete = Boolean(
      state.page2.waterIntake &&
      state.page2.calorieIntake &&
      state.page2.sleepHours &&
      state.page2.sleepSchedule
    );

    btnCalc.disabled = !complete;
    if (complete && !wasPage2Valid) {
      btnCalc.classList.remove('is-ready-pulse');
      void btnCalc.offsetWidth;
      btnCalc.classList.add('is-ready-pulse');
    }
    wasPage2Valid = complete;
  }

  function renderOptionalPage1Chips() {
    renderChips('chips-sex', MENU_CATALOG.sex, {
      selected: state.page1.sex,
      iconKind: 'leaf',
      onSelect: (val) => {
        state.page1.sex = state.page1.sex === val ? '' : val;
        saveState();
        renderOptionalPage1Chips();
      }
    });

    renderChips('chips-activity', MENU_CATALOG.activityLevel, {
      selected: state.page1.activityLevel,
      iconKind: 'leaf',
      onSelect: (val) => {
        state.page1.activityLevel = state.page1.activityLevel === val ? '' : val;
        saveState();
        renderOptionalPage1Chips();
      }
    });
  }

  function hydrateInputsFromState() {
    inWeight.value = state.page1.weight ?? '';
    inHeightCm.value = state.page1.heightCm ?? '';
    inHeightFt.value = state.page1.heightFt ?? '';
    inHeightIn.value = state.page1.heightIn ?? '';
    inAge.value = state.page1.age ?? '';
    syncUnitUI();
    renderOptionalPage1Chips();
    refreshPage1();
    refreshPage2();
  }

  // Weight / Height / Age input listeners
  inWeight.addEventListener('input', () => {
    state.page1.weight = inWeight.value;
    saveState();
    refreshPage1();
  });
  inWeight.addEventListener('blur', () => {
    touched.weight = true;
    refreshPage1();
  });

  inHeightCm.addEventListener('input', () => {
    state.page1.heightCm = inHeightCm.value;
    saveState();
    refreshPage1();
  });
  inHeightCm.addEventListener('blur', () => {
    touched.height = true;
    refreshPage1();
  });

  [inHeightFt, inHeightIn].forEach((el) => {
    el.addEventListener('input', () => {
      state.page1.heightFt = inHeightFt.value;
      state.page1.heightIn = inHeightIn.value;
      saveState();
      refreshPage1();
    });
    el.addEventListener('blur', () => {
      touched.height = true;
      refreshPage1();
    });
  });

  inAge.addEventListener('input', () => {
    state.page1.age = inAge.value;
    saveState();
    refreshPage1();
  });
  inAge.addEventListener('blur', () => {
    touched.age = true;
    refreshPage1();
  });

  // Unit toggles convert existing valid input smoothly for user convenience
  document.querySelectorAll('#toggle-weight-unit .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const nextUnit = btn.dataset.unit;
      if (nextUnit === state.page1.weightUnit) return;
      const currentCheck = validateWeight(state.page1.weight, state.page1.weightUnit);
      state.page1.weightUnit = nextUnit;
      if (currentCheck.valid) {
        const converted = nextUnit === 'LBS' ? kgToLbs(currentCheck.value) : lbsToKg(currentCheck.value);
        state.page1.weight = String(Math.round(converted * 10) / 10);
        inWeight.value = state.page1.weight;
      }
      saveState();
      syncUnitUI();
      refreshPage1();
    });
  });

  document.querySelectorAll('#toggle-height-unit .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const nextUnit = btn.dataset.unit;
      if (nextUnit === state.page1.heightUnit) return;
      const currentCheck = validateHeight({
        unit: state.page1.heightUnit,
        cmRaw: state.page1.heightCm,
        feetRaw: state.page1.heightFt,
        inchesRaw: state.page1.heightIn
      });
      state.page1.heightUnit = nextUnit;
      if (currentCheck.valid) {
        if (nextUnit === 'FEET') {
          const { feet, inches } = cmToFeetInches(currentCheck.cm);
          state.page1.heightFt = String(feet);
          state.page1.heightIn = String(inches);
          inHeightFt.value = state.page1.heightFt;
          inHeightIn.value = state.page1.heightIn;
        } else {
          const cm = Math.round(feetInchesToCm(Number(state.page1.heightFt || 0), Number(state.page1.heightIn || 0)));
          state.page1.heightCm = String(cm);
          inHeightCm.value = state.page1.heightCm;
        }
      }
      saveState();
      syncUnitUI();
      refreshPage1();
    });
  });

  // Reset Page 1 with eraser wipe
  btnReset1.addEventListener('click', () => {
    page1El.classList.remove('is-wiping');
    void page1El.offsetWidth;
    page1El.classList.add('is-wiping');

    state.page1 = {
      weight: '',
      weightUnit: 'KG',
      heightCm: '',
      heightFt: '',
      heightIn: '',
      heightUnit: 'CM',
      age: '',
      sex: '',
      activityLevel: ''
    };
    touched.weight = false;
    touched.height = false;
    touched.age = false;
    wasPage1Valid = false;
    saveState();
    hydrateInputsFromState();
    if (announce) announce('Body details cleared.');
  });

  // Page 1 -> Page 2 flip
  form1.addEventListener('submit', async (e) => {
    e.preventDefault();
    touched.weight = true;
    touched.height = true;
    touched.age = true;
    if (!refreshPage1({ showErrors: true })) {
      if (announce) announce('Please check the highlighted measurements before continuing.');
      return;
    }
    await showPage(2, { animate: true, direction: 'forward' });
  });

  // Page 2 -> Page 1 flip
  btnBack2.addEventListener('click', async () => {
    await showPage(1, { animate: true, direction: 'backward' });
  });

  // Reset Page 2 only
  btnReset2.addEventListener('click', () => {
    page2El.classList.remove('is-wiping');
    void page2El.offsetWidth;
    page2El.classList.add('is-wiping');

    state.page2 = {
      waterIntake: '',
      calorieIntake: '',
      sleepHours: '',
      sleepSchedule: ''
    };
    wasPage2Valid = false;
    saveState();
    refreshPage2();
    if (announce) announce('Daily habits cleared.');
  });

  // Calculate
  form2.addEventListener('submit', (e) => {
    e.preventDefault();
    if (btnCalc.disabled) return;
    onCalculate();
  });

  async function showPage(pageNumber, { animate = false, direction = 'forward' } = {}) {
    const swap = () => {
      page1El.hidden = pageNumber !== 1;
      page2El.hidden = pageNumber !== 2;
      const pill = document.getElementById('header-step-pill');
      if (pill) pill.textContent = `Menu · Page ${pageNumber} of 2`;
    };

    if (animate) {
      await flipMenuCard({ cardEl: card, curlEl: curl, direction, onMidFlip: swap });
    } else {
      swap();
    }
  }

  hydrateInputsFromState();

  return {
    showPage,
    hydrateInputsFromState
  };
}
