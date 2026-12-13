/**
 * NutriPlate — app.js
 * Application CONFIG, state machine (goTo), browser history support,
 * sessionStorage persistence, and desktop kraft-board parallax.
 */

import { createApiClient } from './api.js';
import { playIntroSequence, prefersReducedMotion } from './intro.js';
import { initMenuCard } from './menuCard.js';
import { runSaladLoader } from './loader.js';
import { renderResultsDashboard } from './results.js';
import { initLifestyleFlow } from './lifestyle.js';

export const CONFIG = {
  API_BASE_URL: (window.location.protocol.startsWith('http') && window.location.port === '8080')
    ? ''
    : 'http://localhost:8080',
  USE_MOCK: false,
  REQUEST_TIMEOUT_MS: 12000
};

const STORAGE_KEY = 'nutriplate_session_v1';

function createInitialState() {
  return {
    currentScreen: 'intro',
    menuPage: 1,
    page1: {
      weight: '',
      weightUnit: 'KG',
      heightCm: '',
      heightFt: '',
      heightIn: '',
      heightUnit: 'CM',
      age: '',
      sex: '',
      activityLevel: ''
    },
    page2: {
      waterIntake: '',
      calorieIntake: '',
      sleepHours: '',
      sleepSchedule: ''
    },
    lifestyle: {
      activityLevel: '',
      exerciseFrequency: '',
      exerciseDurationMin: 30,
      exerciseTypes: [],
      otherExerciseType: '',
      dailySteps: '',
      conditions: [],
      otherCondition: '',
      dietaryRestrictions: [],
      otherDiet: '',
      allergies: [],
      otherAllergy: ''
    },
    results: {
      bmiResult: null,
      nutritionResult: null,
      lifestyleResult: null,
      recommendationResult: null
    }
  };
}

function loadPersistedState() {
  const base = createInitialState();
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return base;
    const parsed = JSON.parse(raw);
    return {
      ...base,
      ...parsed,
      page1: { ...base.page1, ...(parsed.page1 || {}) },
      page2: { ...base.page2, ...(parsed.page2 || {}) },
      lifestyle: { ...base.lifestyle, ...(parsed.lifestyle || {}) },
      results: { ...base.results, ...(parsed.results || {}) }
    };
  } catch (_) {
    return base;
  }
}

const state = loadPersistedState();
const api = createApiClient(CONFIG);

function saveState() {
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch (_) {
    /* sessionStorage unavailable */
  }
}

function announce(message) {
  const el = document.getElementById('sr-announcer');
  if (!el) return;
  el.textContent = '';
  requestAnimationFrame(() => {
    el.textContent = message;
  });
}

const SCREENS = {
  intro: document.getElementById('screen-intro'),
  menu: document.getElementById('screen-menu'),
  loader: document.getElementById('screen-loader'),
  results: document.getElementById('screen-results'),
  lifestyle: document.getElementById('screen-lifestyle')
};

const STEP_LABELS = {
  intro: 'Welcome',
  menu: 'Menu · Step 1',
  loader: 'Preparing…',
  results: 'Results Dashboard',
  lifestyle: 'Lifestyle Menu'
};

let menuCtrl = null;
let lifestyleCtrl = null;

export function goTo(screen, { pushHistory = true, menuPage = null } = {}) {
  if (!SCREENS[screen]) return;

  if (screen === 'menu' && menuPage != null) {
    state.menuPage = menuPage;
    if (menuCtrl) menuCtrl.showPage(menuPage, { animate: false });
  }

  state.currentScreen = screen;
  document.body.dataset.screen = screen;

  Object.entries(SCREENS).forEach(([key, el]) => {
    const active = key === screen;
    el.classList.toggle('is-active', active);
  });

  const pill = document.getElementById('header-step-pill');
  if (pill) {
    pill.textContent = screen === 'menu'
      ? `Menu · Page ${state.menuPage || 1} of 2`
      : STEP_LABELS[screen] || '';
  }

  saveState();

  if (pushHistory && screen !== 'loader') {
    const hash = screen === 'menu' ? `#menu-${state.menuPage || 1}` : `#${screen}`;
    if (window.location.hash !== hash) {
      window.history.pushState({ screen, menuPage: state.menuPage }, '', hash);
    }
  }

  window.scrollTo({ top: 0, behavior: 'auto' });

  if (screen === 'results') {
    renderResultsDashboard({
      state,
      useMock: CONFIG.USE_MOCK,
      announce,
      onOpenLifestyle: () => {
        lifestyleCtrl.openAtCourse(1);
        goTo('lifestyle');
      },
      onRecalculate: () => {
        goTo('menu', { menuPage: 1 });
      },
      onStartOver: () => {
        const fresh = createInitialState();
        state.page1 = fresh.page1;
        state.page2 = fresh.page2;
        state.lifestyle = fresh.lifestyle;
        state.results = fresh.results;
        state.menuPage = 1;
        saveState();
        menuCtrl.hydrateInputsFromState();
        goTo('menu', { menuPage: 1 });
      }
    });
  }
}

async function handleHealthCalculate() {
  goTo('loader', { pushHistory: false });
  await runSaladLoader({
    taskPromise: () => api.runHealthAssessment(state.page1, state.page2),
    short: false,
    onSuccess: ({ bmiResult, nutritionResult, recommendationResult }) => {
      state.results.bmiResult = bmiResult;
      state.results.nutritionResult = nutritionResult;
      state.results.recommendationResult = recommendationResult || null;
      saveState();
      goTo('results');
    },
    onEdit: () => {
      goTo('menu', { menuPage: 2 });
    }
  });
}

async function handleLifestyleSubmit() {
  goTo('loader', { pushHistory: false });
  await runSaladLoader({
    taskPromise: async () => {
      const lifestyleResult = await api.assessLifestyle(state.lifestyle);
      let recommendationResult = null;
      try {
        recommendationResult = await api.generateRecommendations(
          state.page1,
          state.page2,
          state.lifestyle,
          state.results.bmiResult?.dailyCalories
        );
      } catch (err) {
        console.warn('Recommendation refresh was unavailable; keeping the previous recommendations.', err);
      }
      return { lifestyleResult, recommendationResult };
    },
    short: true,
    onSuccess: ({ lifestyleResult, recommendationResult }) => {
      state.results.lifestyleResult = lifestyleResult;
      if (recommendationResult) {
        state.results.recommendationResult = recommendationResult;
      }
      saveState();
      goTo('results');
    },
    onEdit: () => {
      goTo('lifestyle');
    }
  });
}

function setupBoardParallax() {
  if (prefersReducedMotion()) return;
  const layers = [
    document.getElementById('menu-parallax'),
    document.getElementById('lifestyle-parallax')
  ].filter(Boolean);

  window.addEventListener('pointermove', (e) => {
    if (window.innerWidth < 1024) return;
    if (state.currentScreen !== 'menu' && state.currentScreen !== 'lifestyle') return;
    const nx = (e.clientX / window.innerWidth - 0.5) * 18;
    const ny = (e.clientY / window.innerHeight - 0.5) * 14;
    layers.forEach((layer) => {
      layer.style.transform = `translate3d(${-nx}px, ${-ny}px, 0)`;
    });
  }, { passive: true });
}

function registerServiceWorker() {
  if ('serviceWorker' in navigator && window.location.protocol.startsWith('http')) {
    navigator.serviceWorker.register('./sw.js').catch(() => undefined);
  }
}

function bootstrap() {
  menuCtrl = initMenuCard({
    state,
    saveState,
    announce,
    onCalculate: handleHealthCalculate
  });

  lifestyleCtrl = initLifestyleFlow({
    state,
    saveState,
    announce,
    onBackToResults: () => goTo('results'),
    onSubmitLifestyle: handleLifestyleSubmit
  });

  document.getElementById('brand-home-link').addEventListener('click', (e) => {
    e.preventDefault();
    goTo('menu', { menuPage: 1 });
  });

  document.getElementById('btn-replay-intro').addEventListener('click', () => {
    goTo('intro', { pushHistory: false });
    playIntroSequence({
      onDone: () => goTo('menu', { menuPage: 1 })
    });
  });

  window.addEventListener('popstate', (event) => {
    const target = event.state?.screen;
    if (target && SCREENS[target]) {
      if (target === 'results' && !state.results.bmiResult) {
        goTo('menu', { pushHistory: false, menuPage: 1 });
        return;
      }
      goTo(target, { pushHistory: false, menuPage: event.state?.menuPage });
    } else {
      goTo('menu', { pushHistory: false, menuPage: 1 });
    }
  });

  setupBoardParallax();
  registerServiceWorker();

  // Restore deep-linked session screen when results already exist, otherwise play intro
  const hash = window.location.hash;
  if (hash === '#results' && state.results.bmiResult && state.results.nutritionResult) {
    goTo('results', { pushHistory: false });
  } else if (hash === '#menu-2' && state.page1.weight && state.page1.age) {
    goTo('menu', { pushHistory: false, menuPage: 2 });
  } else if (hash === '#menu-1') {
    goTo('menu', { pushHistory: false, menuPage: 1 });
  } else {
    goTo('intro', { pushHistory: false });
    playIntroSequence({
      onDone: () => goTo('menu', { menuPage: 1 })
    });
  }
}

bootstrap();
