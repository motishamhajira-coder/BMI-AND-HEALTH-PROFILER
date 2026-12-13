/**
 * NutriPlate — results.js
 * Screen 5: Split-screen Results Dashboard + lazy-loaded Chart.js 4 Gauge & Radar.
 */

import { MENU_CATALOG } from './menuCard.js';
import { prefersReducedMotion } from './intro.js';
import { classifyBmi, computeHealthScores, kgToLbs } from './validation.js';

let chartJsPromise = null;
let gaugeChart = null;
let radarChart = null;

function loadChartJs() {
  if (window.Chart) return Promise.resolve(window.Chart);
  if (chartJsPromise) return chartJsPromise;

  chartJsPromise = new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = 'https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js';
    script.async = true;
    script.onload = () => resolve(window.Chart);
    script.onerror = () => reject(new Error('Chart.js CDN unavailable'));
    document.head.appendChild(script);
  });
  return chartJsPromise;
}

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function formatEnumLabel(value) {
  return String(value || '')
    .toLowerCase()
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

const WATER_MIDPOINTS = {
  LESS_THAN_1_LITRE: 0.65,
  ONE_TO_TWO_LITRES: 1.5,
  TWO_TO_THREE_LITRES: 2.5,
  MORE_THAN_3_LITRES: 3.4
};

const CALORIE_LABELS = Object.fromEntries(MENU_CATALOG.calories.map((c) => [c.value, c.label]));
const WATER_LABELS = Object.fromEntries(MENU_CATALOG.water.map((w) => [w.value, w.label]));
const SLEEP_LABELS = Object.fromEntries(MENU_CATALOG.sleep.map((s) => [s.value, s.label]));

const gaugeNeedlePlugin = {
  id: 'nutriGaugeNeedle',
  afterDatasetsDraw(chart, _args, pluginOptions) {
    const bmiValue = Number(pluginOptions?.bmiValue);
    if (!Number.isFinite(bmiValue)) return;

    const { ctx, chartArea } = chart;
    const meta = chart.getDatasetMeta(0);
    if (!meta?.data?.length) return;

    // Map BMI 12..40 cleanly across the 180-degree semi-circle
    const minBmi = 12;
    const maxBmi = 40;
    const clamped = Math.max(minBmi, Math.min(maxBmi, bmiValue));
    const ratio = (clamped - minBmi) / (maxBmi - minBmi);
    const angle = Math.PI + ratio * Math.PI;

    const firstArc = meta.data[0];
    const cx = firstArc.x;
    const cy = firstArc.y;
    const outerR = firstArc.outerRadius;
    const needleLen = outerR * 0.78;

    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(angle);

    // Needle body
    ctx.beginPath();
    ctx.moveTo(-6, -4);
    ctx.lineTo(needleLen, 0);
    ctx.lineTo(-6, 4);
    ctx.closePath();
    ctx.fillStyle = '#2F4A3A';
    ctx.fill();

    // Pivot cap
    ctx.beginPath();
    ctx.arc(0, 0, 7, 0, Math.PI * 2);
    ctx.fillStyle = '#F2795B';
    ctx.fill();
    ctx.lineWidth = 2.5;
    ctx.strokeStyle = '#2F4A3A';
    ctx.stroke();

    ctx.restore();

    if (chartArea) {
      ctx.save();
      ctx.font = '600 11px Inter, sans-serif';
      ctx.fillStyle = '#4F4D47';
      ctx.textAlign = 'center';
      ctx.fillText('12', cx - outerR + 10, cy - 4);
      ctx.fillText('40+', cx + outerR - 12, cy - 4);
      ctx.restore();
    }
  }
};

async function renderCharts({ bmiValue, scores }) {
  const gaugeCanvas = document.getElementById('chart-bmi-gauge');
  const radarCanvas = document.getElementById('chart-health-radar');

  try {
    const Chart = await loadChartJs();

    if (gaugeChart) gaugeChart.destroy();
    if (radarChart) radarChart.destroy();

    // Semi-circular BMI gauge with 4 zones scaled across [12..40] (widths: 6.5, 6.5, 5, 10)
    gaugeChart = new Chart(gaugeCanvas.getContext('2d'), {
      type: 'doughnut',
      data: {
        labels: ['Underweight (<18.5)', 'Normal (18.5–24.9)', 'Overweight (25–29.9)', 'Obese (≥30)'],
        datasets: [{
          data: [6.5, 6.5, 5, 10],
          backgroundColor: ['#4A90D9', '#4CAF50', '#F5A623', '#E0533D'],
          borderColor: '#FFFDF7',
          borderWidth: 2.5,
          hoverOffset: 3
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        rotation: -90,
        circumference: 180,
        cutout: '68%',
        animation: prefersReducedMotion() ? false : { duration: 750 },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => ctx.label
            }
          },
          nutriGaugeNeedle: { bmiValue }
        }
      },
      plugins: [gaugeNeedlePlugin]
    });

    const radarLabels = ['BMI', 'Hydration', 'Sleep', 'Nutrition'];
    const radarValues = [scores.bmi, scores.hydration, scores.sleep, scores.nutrition];
    if (scores.activity != null) {
      radarLabels.push('Activity');
      radarValues.push(scores.activity);
    }

    radarChart = new Chart(radarCanvas.getContext('2d'), {
      type: 'radar',
      data: {
        labels: radarLabels,
        datasets: [{
          label: 'Wellness Index',
          data: radarValues,
          backgroundColor: 'rgba(139, 174, 143, 0.34)',
          borderColor: '#2F4A3A',
          borderWidth: 2.2,
          pointBackgroundColor: '#F2795B',
          pointBorderColor: '#2F4A3A',
          pointBorderWidth: 1.5,
          pointRadius: 4.5
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: prefersReducedMotion() ? false : { duration: 700 },
        scales: {
          r: {
            min: 0,
            max: 100,
            ticks: {
              stepSize: 25,
              backdropColor: 'transparent',
              color: '#4F4D47',
              font: { size: 10 }
            },
            grid: { color: 'rgba(47, 74, 58, 0.16)' },
            angleLines: { color: 'rgba(47, 74, 58, 0.16)' },
            pointLabels: {
              color: '#2F4A3A',
              font: { family: 'Inter, sans-serif', size: 12, weight: '600' }
            }
          }
        },
        plugins: {
          legend: { display: false }
        }
      }
    });
  } catch (_) {
    /* Graceful fallback if CDN is blocked offline */
    gaugeCanvas.parentElement.innerHTML = `<p class="menu-subhint" style="padding:2rem 0;">BMI ${bmiValue.toFixed(1)} — interactive gauge unavailable offline.</p>`;
  }
}

function renderLifestyleSummaryCards(lifestyleRes, lifestyleState) {
  const host = document.getElementById('lifestyle-summary-grid');
  if (!lifestyleRes) {
    host.hidden = true;
    host.innerHTML = '';
    return;
  }

  host.hidden = false;

  const steps = Number(lifestyleRes.averageDailySteps ?? lifestyleState.dailySteps ?? 0);
  const stepGoal = 8000;
  const pct = Math.min(100, Math.round((steps / stepGoal) * 100));
  const circumference = 2 * Math.PI * 34;
  const dashOffset = circumference - (pct / 100) * circumference;

  const exTypes = (lifestyleState.exerciseTypes?.length ? lifestyleState.exerciseTypes : [lifestyleRes.exerciseType])
    .filter(Boolean)
    .map((t) => (t === 'OTHER' && lifestyleState.otherExerciseType ? lifestyleState.otherExerciseType : formatEnumLabel(t)));

  const conditions = (lifestyleRes.healthConditions || []).map((c) =>
    c === 'OTHER' && lifestyleRes.otherHealthCondition ? lifestyleRes.otherHealthCondition : formatEnumLabel(c)
  );
  const diets = (lifestyleRes.dietaryRestrictions || []).map((d) =>
    d === 'OTHER' && lifestyleRes.otherDietaryRestriction ? lifestyleRes.otherDietaryRestriction : formatEnumLabel(d)
  );
  const allergies = (lifestyleRes.foodAllergies || []).map((a) =>
    a === 'OTHER' && lifestyleRes.otherFoodAllergy ? lifestyleRes.otherFoodAllergy : formatEnumLabel(a)
  );

  host.innerHTML = `
    <article class="results-card" aria-labelledby="res-life-act-h">
      <div class="card-head">
        <h2 class="card-title" id="res-life-act-h">Physical Activity</h2>
        <span class="badge-soft is-good">${escapeHtml(formatEnumLabel(lifestyleRes.physicalActivity))}</span>
      </div>
      <p class="menu-subhint">
        Frequency: <strong>${escapeHtml(formatEnumLabel(lifestyleRes.exerciseFrequency))}</strong> ·
        Weekly active time: <strong class="tabular-nums">${lifestyleRes.weeklyExerciseDurationMinutes} min</strong>
      </p>
      <div class="tag-row" aria-label="Selected exercise types">
        ${exTypes.map((t) => `<span class="tag-pill">${escapeHtml(t)}</span>`).join('')}
      </div>
      <p class="tip-list" style="padding-left:0; list-style:none;">${escapeHtml(lifestyleRes.activitySuggestions)}</p>
    </article>

    <article class="results-card" aria-labelledby="res-life-steps-h">
      <div class="card-head">
        <h2 class="card-title" id="res-life-steps-h">Daily Steps</h2>
        <span class="badge-soft tabular-nums">${steps.toLocaleString()} steps/day</span>
      </div>
      <div class="step-ring-row">
        <svg class="step-ring-svg" viewBox="0 0 84 84" aria-hidden="true">
          <circle cx="42" cy="42" r="34" fill="none" stroke="rgba(47,74,58,0.14)" stroke-width="8"/>
          <circle cx="42" cy="42" r="34" fill="none" stroke="#F2795B" stroke-width="8"
            stroke-linecap="round"
            stroke-dasharray="${circumference.toFixed(1)}"
            stroke-dashoffset="${dashOffset.toFixed(1)}"
            transform="rotate(-90 42 42)"/>
          <text x="42" y="46" text-anchor="middle" font-family="Inter, sans-serif" font-size="14" font-weight="700" fill="#2F4A3A">${pct}%</text>
        </svg>
        <div>
          <p class="menu-subhint">Illustrative target: <strong>${stepGoal.toLocaleString()} steps/day</strong></p>
          <p class="menu-subhint" style="margin-top:0.25rem;">${escapeHtml(lifestyleRes.movementSuggestions)}</p>
        </div>
      </div>
    </article>

    <article class="results-card" aria-labelledby="res-life-cond-h">
      <div class="card-head">
        <h2 class="card-title" id="res-life-cond-h">Health Conditions &amp; Precautions</h2>
      </div>
      <div class="tag-row">
        ${conditions.map((c) => `<span class="tag-pill">${escapeHtml(c)}</span>`).join('')}
      </div>
      <ul class="tip-list">
        ${(lifestyleRes.precautions?.length
          ? lifestyleRes.precautions
          : ['No specific condition precautions noted. Consult a qualified doctor before major diet or exercise changes.']
        ).map((p) => `<li>${escapeHtml(p)}</li>`).join('')}
      </ul>
    </article>

    <article class="results-card" aria-labelledby="res-life-diet-h">
      <div class="card-head">
        <h2 class="card-title" id="res-life-diet-h">Diet &amp; Food Allergies</h2>
      </div>
      <p class="menu-subhint">Dietary preferences:</p>
      <div class="tag-row">
        ${diets.map((d) => `<span class="tag-pill">${escapeHtml(d)}</span>`).join('')}
      </div>
      <p class="menu-subhint">Food allergies:</p>
      <div class="tag-row">
        ${allergies.map((a) => `<span class="tag-pill">${escapeHtml(a)}</span>`).join('')}
      </div>
      <ul class="tip-list">
        ${(lifestyleRes.suitableFoodGuidance || []).map((f) => `<li>${escapeHtml(f)}</li>`).join('')}
      </ul>
    </article>
  `;
}

const PRIORITY_LABELS = {
  MEDICAL_SAFETY: 'Safety first',
  DIRECT: 'Personalised',
  GENERAL: 'General',
  CONTEXTUAL: 'Context'
};

function renderRecommendations(recommendationResult) {
  const panel = document.getElementById('recommendations-panel');
  const list = document.getElementById('recommendation-list');
  if (!panel || !list) return;

  const items = recommendationResult?.recommendations;
  if (!Array.isArray(items) || items.length === 0) {
    panel.hidden = true;
    list.innerHTML = '';
    return;
  }

  panel.hidden = false;

  const badge = document.getElementById('recs-status-badge');
  badge.textContent = recommendationResult.clusterAssignmentAvailable ? 'Personalised' : 'Rule-based';
  badge.className = 'badge-soft';

  const note = document.getElementById('recs-status-note');
  note.textContent = recommendationResult.clusterNote || '';

  list.innerHTML = items.map((item) => {
    const priorityLabel = PRIORITY_LABELS[item.priority] || formatEnumLabel(item.priority);
    const categoryLabel = item.categoryLabel || formatEnumLabel(item.category);
    return `
      <article class="rec-item">
        <div class="rec-item-head">
          <span class="tag-pill">${escapeHtml(categoryLabel)}</span>
          <span class="badge-soft ${item.priority === 'MEDICAL_SAFETY' ? 'is-warn' : ''}">${escapeHtml(priorityLabel)}</span>
        </div>
        <p class="rec-item-text">${escapeHtml(item.text)}</p>
        <p class="menu-subhint">Why this: ${escapeHtml(item.reason)}</p>
      </article>
    `;
  }).join('');
}

export function renderResultsDashboard({
  state,
  useMock,
  announce,
  onOpenLifestyle,
  onRecalculate,
  onStartOver
}) {
  const { bmiResult, nutritionResult, lifestyleResult, recommendationResult } = state.results;
  if (!bmiResult || !nutritionResult) return;

  const modeBadge = document.getElementById('results-mode-badge');
  modeBadge.textContent = useMock ? 'Demo Mode (Mock API)' : 'Spring Boot REST API';

  // Left Panel: BMI Summary
  const bmiVal = Number(bmiResult.bmi);
  const band = classifyBmi(bmiVal);
  const bmiNumEl = document.getElementById('res-bmi-value');
  const bmiPillEl = document.getElementById('res-bmi-pill');
  const bmiLabelEl = document.getElementById('res-bmi-label');

  bmiPillEl.style.backgroundColor = band.color;
  bmiPillEl.style.color = band.key === 'OVERWEIGHT' ? '#1B2F23' : '#FFFFFF';
  bmiLabelEl.textContent = band.label;

  if (!prefersReducedMotion() && window.gsap) {
    const counter = { val: 0 };
    window.gsap.to(counter, {
      val: bmiVal,
      duration: 0.9,
      ease: 'power2.out',
      onUpdate: () => {
        bmiNumEl.textContent = counter.val.toFixed(1);
      }
    });
  } else {
    bmiNumEl.textContent = bmiVal.toFixed(1);
  }

  const minKg = bmiResult.healthyWeightRange?.minimumKg;
  const maxKg = bmiResult.healthyWeightRange?.maximumKg;
  const healthyEl = document.getElementById('res-healthy-range');
  if (minKg != null && maxKg != null) {
    if (state.page1.weightUnit === 'LBS') {
      healthyEl.textContent = `Healthy range: ${Math.round(kgToLbs(minKg))}–${Math.round(kgToLbs(maxKg))} lbs (${minKg}–${maxKg} kg)`;
    } else {
      healthyEl.textContent = `Healthy range: ${minKg}–${maxKg} kg`;
    }
  }

  document.getElementById('res-bmi-explanation').textContent = bmiResult.explanation || '';

  const recapEl = document.getElementById('res-recap-chips');
  const weightText = `${state.page1.weight} ${state.page1.weightUnit.toLowerCase()}`;
  const heightText = state.page1.heightUnit === 'FEET'
    ? `${state.page1.heightFt} ft ${state.page1.heightIn || 0} in`
    : `${state.page1.heightCm} cm`;

  recapEl.innerHTML = `
    <span class="recap-chip">Age: ${escapeHtml(state.page1.age)} yrs</span>
    <span class="recap-chip">Weight: ${escapeHtml(weightText)}</span>
    <span class="recap-chip">Height: ${escapeHtml(heightText)}</span>
  `;

  // Right Panel 1: Hydration
  const waterMid = WATER_MIDPOINTS[state.page2.waterIntake] ?? 1.5;
  const estHydration = Number(nutritionResult.estimatedHydrationRequirementLitres || 2.0);
  const hydMaxScale = Math.max(3.5, waterMid, estHydration);
  const hydBadge = document.getElementById('res-hydration-badge');
  const hydAtGoal = nutritionResult.hydrationStatus === 'AT_OR_ABOVE_ESTIMATE';
  hydBadge.textContent = hydAtGoal ? 'Meets baseline' : 'Room to sip more';
  hydBadge.className = `badge-soft ${hydAtGoal ? 'is-good' : 'is-warn'}`;

  document.getElementById('res-hydration-summary').textContent = nutritionResult.hydrationComparison || '';
  document.getElementById('res-hydration-bars').innerHTML = `
    <div class="meter-row">
      <span>Reported (${escapeHtml(WATER_LABELS[state.page2.waterIntake] || '')})</span>
      <span class="tabular-nums">~${waterMid.toFixed(1)} L</span>
    </div>
    <div class="meter-track"><div class="meter-fill is-blue" style="width:${Math.round((waterMid / hydMaxScale) * 100)}%"></div></div>
    <div class="meter-row">
      <span>Estimated baseline</span>
      <span class="tabular-nums">${estHydration.toFixed(1)} L / day</span>
    </div>
    <div class="meter-track"><div class="meter-fill" style="width:${Math.round((estHydration / hydMaxScale) * 100)}%"></div></div>
  `;

  const hydTips = (nutritionResult.recommendations || []).filter((r) => /water|fluid|hydrat/i.test(r));
  document.getElementById('res-hydration-tips').innerHTML = (hydTips.length
    ? hydTips
    : [
        'Keep a glass or bottle within reach across work and meals.',
        'Increase fluids on warm days or around physical activity.'
      ]
  ).map((t) => `<li>${escapeHtml(t)}</li>`).join('');

  // Right Panel 2: Calories (neutral wording)
  const repCal = nutritionResult.reportedCalories;
  const estCal = nutritionResult.estimatedDailyCalories;
  const calBadge = document.getElementById('res-calories-badge');
  const calMapText = {
    CLOSE_TO_ESTIMATE: 'Near your estimate',
    ABOVE_ESTIMATE: 'Above your estimate',
    BELOW_ESTIMATE: 'Below your estimate',
    UNAVAILABLE_NO_TDEE: 'Add sex/activity for TDEE',
    UNAVAILABLE_INTAKE_NOT_REPORTED: 'Intake not specified'
  };
  calBadge.textContent = calMapText[nutritionResult.calorieComparison] || 'Estimated overview';
  calBadge.className = `badge-soft ${nutritionResult.calorieComparison === 'CLOSE_TO_ESTIMATE' ? 'is-good' : ''}`;

  const calChosenLabel = CALORIE_LABELS[state.page2.calorieIntake] || 'Not sure';
  document.getElementById('res-calories-summary').textContent =
    estCal != null && repCal != null
      ? `You selected ${calChosenLabel} compared with an estimated daily energy need of ~${Math.round(estCal)} kcal. Individual energy needs vary.`
      : `You selected ${calChosenLabel}. Daily energy requirements vary by muscle mass, genetics, and movement.`;

  const calBars = document.getElementById('res-calories-bars');
  if (repCal != null || estCal != null) {
    const calScale = Math.max(3500, repCal || 0, estCal || 0);
    calBars.innerHTML = `
      ${repCal != null ? `
        <div class="meter-row"><span>Reported intake</span><span class="tabular-nums">~${Math.round(repCal)} kcal</span></div>
        <div class="meter-track"><div class="meter-fill is-coral" style="width:${Math.round((repCal / calScale) * 100)}%"></div></div>
      ` : ''}
      ${estCal != null ? `
        <div class="meter-row"><span>Estimated daily need (TDEE)</span><span class="tabular-nums">${Math.round(estCal)} kcal</span></div>
        <div class="meter-track"><div class="meter-fill" style="width:${Math.round((estCal / calScale) * 100)}%"></div></div>
      ` : ''}
    `;
  } else {
    calBars.innerHTML = '';
  }

  document.getElementById('res-calories-tips').innerHTML = `
    <li>Focus on balanced plates: vegetables, fiber, quality protein, and whole grains.</li>
    <li>Calorie estimates are reference points — hunger, fullness, and energy matter too.</li>
  `;

  // Right Panel 3: Sleep
  const sleepBadge = document.getElementById('res-sleep-pattern-badge');
  sleepBadge.textContent = nutritionResult.regularSleepSchedule ? 'Regular pattern' : 'Irregular pattern';
  sleepBadge.className = `badge-soft ${nutritionResult.regularSleepSchedule ? 'is-good' : 'is-warn'}`;
  document.getElementById('res-sleep-summary').textContent =
    `${SLEEP_LABELS[state.page2.sleepHours] || ''} · ${nutritionResult.sleepAssessment || ''}`;

  const sleepTips = (nutritionResult.recommendations || []).filter((r) => /sleep|wake|routine/i.test(r));
  document.getElementById('res-sleep-tips').innerHTML = (sleepTips.length
    ? sleepTips
    : [
        'Aim for a steady wake time most days of the week.',
        'Dim bright screens 30–45 minutes before bed to support deeper rest.'
      ]
  ).map((t) => `<li>${escapeHtml(t)}</li>`).join('');

  // Right Panel 4: Radar Scores
  const scores = computeHealthScores({ bmiResult, nutritionResult, lifestyleResult, bmiRes: bmiResult, nutritionRes: nutritionResult, lifestyleRes: lifestyleResult });
  const pillEntries = [
    ['BMI', scores.bmi],
    ['Hydration', scores.hydration],
    ['Sleep', scores.sleep],
    ['Nutrition', scores.nutrition]
  ];
  if (scores.activity != null) pillEntries.push(['Activity', scores.activity]);
  document.getElementById('res-score-pills').innerHTML = pillEntries
    .map(([k, v]) => `<span class="recap-chip">${k}: <strong class="tabular-nums">${v}/100</strong></span>`)
    .join('');

  renderCharts({ bmiValue: bmiVal, scores });

  // Bottom Section: Lifestyle CTA + optional Summary Cards
  const ctaBtn = document.getElementById('btn-start-lifestyle');
  const ctaHeading = document.getElementById('lifestyle-cta-heading');
  if (lifestyleResult) {
    ctaHeading.textContent = 'Update your Lifestyle Assessment';
    ctaBtn.textContent = 'Edit Lifestyle Assessment →';
  } else {
    ctaHeading.textContent = 'Take the Lifestyle Assessment →';
    ctaBtn.textContent = 'Take the Lifestyle Assessment →';
  }
  renderLifestyleSummaryCards(lifestyleResult, state.lifestyle);
  renderRecommendations(recommendationResult);

  ctaBtn.onclick = onOpenLifestyle;
  document.getElementById('btn-recalculate').onclick = onRecalculate;
  document.getElementById('btn-start-over').onclick = onStartOver;
  document.getElementById('btn-print-summary').onclick = () => window.print();

  // Split-screen entrance animation
  if (!prefersReducedMotion() && window.gsap) {
    const gsap = window.gsap;
    gsap.fromTo('#results-left', { x: -32, opacity: 0 }, { x: 0, opacity: 1, duration: 0.55, ease: 'power3.out' });
    gsap.fromTo(
      '#results-right .results-card',
      { y: 20, opacity: 0 },
      { y: 0, opacity: 1, duration: 0.48, stagger: 0.09, ease: 'power2.out' }
    );
  }

  if (announce) {
    announce(`Your BMI is ${bmiVal.toFixed(1)}, classified as ${band.label}.`);
  }
}
