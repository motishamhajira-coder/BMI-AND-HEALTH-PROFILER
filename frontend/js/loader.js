/**
 * NutriPlate — loader.js
 * Screen 4: Salad-Assembling Loader (24-frame salad_sprites.webp + GSAP garnish arcs)
 * Runs alongside the Spring Boot API call, splits open on completion, or tumbles on error.
 */

import { playSprite, prefersReducedMotion } from './intro.js';

const CAPTIONS = [
  'Chopping your numbers…',
  'Tossing your habits…',
  'Plating your results…'
];

const GARNISH_SVGS = [
  { id: 'tomato', svg: '<svg width="34" height="34" viewBox="0 0 34 34"><circle cx="17" cy="17" r="14" fill="#E0533D"/><circle cx="17" cy="17" r="10" fill="#F2795B"/><circle cx="13" cy="14" r="2" fill="#F3EBD0"/><circle cx="21" cy="14" r="2" fill="#F3EBD0"/><circle cx="17" cy="21" r="2" fill="#F3EBD0"/></svg>' },
  { id: 'cucumber', svg: '<svg width="32" height="32" viewBox="0 0 32 32"><circle cx="16" cy="16" r="13" fill="#4CAF50"/><circle cx="16" cy="16" r="9.5" fill="#C8E6C9"/><circle cx="16" cy="16" r="2" fill="#8BAE8F"/></svg>' },
  { id: 'carrot', svg: '<svg width="30" height="30" viewBox="0 0 30 30"><circle cx="15" cy="15" r="12" fill="#F5A623"/><circle cx="15" cy="15" r="6" fill="#F9C97B"/></svg>' },
  { id: 'onion', svg: '<svg width="32" height="32" viewBox="0 0 32 32"><circle cx="16" cy="16" r="12" fill="none" stroke="#9C4D8B" stroke-width="4"/><circle cx="16" cy="16" r="7" fill="none" stroke="#C58BB8" stroke-width="2.5"/></svg>' },
  { id: 'olive', svg: '<svg width="24" height="24" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="#2F4A3A"/><circle cx="12" cy="12" r="4" fill="#F3EBD0"/></svg>' },
  { id: 'lettuce', svg: '<svg width="36" height="36" viewBox="0 0 36 36"><path d="M6 22c0-9 7-16 18-16 3 7 0 18-10 21-4 1-8-1-8-5z" fill="#8BAE8F" stroke="#2F4A3A" stroke-width="1.5"/></svg>' }
];

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function playSplitCurtainReveal() {
  if (prefersReducedMotion() || !window.gsap) return Promise.resolve();

  const curtain = document.createElement('div');
  curtain.className = 'split-curtain';
  curtain.innerHTML = '<div class="split-curtain-half left"></div><div class="split-curtain-half right"></div>';
  document.body.appendChild(curtain);

  return new Promise((resolve) => {
    const left = curtain.querySelector('.left');
    const right = curtain.querySelector('.right');
    const tl = window.gsap.timeline({
      onComplete: () => {
        curtain.remove();
        resolve();
      }
    });
    tl.to(left, { xPercent: -100, duration: 0.55, ease: 'power3.inOut' }, 0)
      .to(right, { xPercent: 100, duration: 0.55, ease: 'power3.inOut' }, 0);
  });
}

/**
 * Runs the salad-assembling loader while awaiting `taskPromise`.
 * Minimum duration ensures the animation completes cleanly (2500ms normal, 1100ms short).
 */
export async function runSaladLoader({ taskPromise, short = false, onSuccess, onEdit }) {
  const canvas = document.getElementById('salad-canvas');
  const bowlStage = document.getElementById('salad-bowl-stage');
  const garnishLayer = document.getElementById('salad-garnish-layer');
  const captionEl = document.getElementById('loader-caption');
  const errorCard = document.getElementById('loader-error-card');
  const errorMsgEl = document.getElementById('loader-error-message');
  const retryBtn = document.getElementById('btn-loader-retry');
  const editBtn = document.getElementById('btn-loader-edit');

  errorCard.hidden = true;
  garnishLayer.innerHTML = '';
  captionEl.textContent = CAPTIONS[0];

  const minMs = short ? 1150 : 2500;
  const reduced = prefersReducedMotion();
  let spritePlayer = null;
  let captionTimer = null;
  let garnishEls = [];

  if (!reduced && window.gsap) {
    window.gsap.set(bowlStage, { clearProps: 'transform,opacity' });

    // Start 24-frame salad sprite sheet (6x4)
    try {
      spritePlayer = await playSprite(canvas, {
        src: 'assets/animations/salad_sprites.webp',
        frames: 24,
        cols: 6,
        rows: 4,
        startFrame: 0,
        endFrame: 23,
        fps: short ? 20 : 10,
        loop: false,
        keyBlack: true
      });
    } catch (_) {
      /* Continue with SVG garnishes if sprite fails */
    }

    // Arc in flying SVG veggies around the bowl rim
    const gsap = window.gsap;
    const garnishTl = gsap.timeline();
    const starts = [
      { x: -155, y: -90 },
      { x: 155, y: -85 },
      { x: -165, y: 20 },
      { x: 165, y: 30 },
      { x: -95, y: -145 },
      { x: 105, y: -140 }
    ];

    GARNISH_SVGS.forEach((item, idx) => {
      const node = document.createElement('div');
      node.style.position = 'absolute';
      node.style.left = '50%';
      node.style.top = '50%';
      node.style.marginLeft = '-16px';
      node.style.marginTop = '-16px';
      node.innerHTML = item.svg;
      garnishLayer.appendChild(node);
      garnishEls.push(node);

      const fromPos = starts[idx % starts.length];
      const landX = (Math.random() - 0.5) * 76;
      const landY = (Math.random() - 0.5) * 64;
      const delay = idx * (short ? 0.08 : 0.24);

      garnishTl.fromTo(
        node,
        { x: fromPos.x, y: fromPos.y, scale: 0.7, opacity: 0, rotation: -65 },
        {
          x: landX,
          y: landY,
          scale: 0.92,
          opacity: 0.95,
          rotation: (Math.random() - 0.5) * 50,
          duration: short ? 0.35 : 0.65,
          ease: 'back.out(1.4)'
        },
        delay
      ).to(
        node,
        { opacity: 0, scale: 0.55, duration: 0.25 },
        delay + (short ? 0.35 : 0.65)
      );
    });
  } else {
    try {
      const staticFrame = await playSprite(canvas, {
        src: 'assets/animations/salad_sprites.webp',
        frames: 24,
        cols: 6,
        rows: 4,
        startFrame: 23,
        endFrame: 23,
        fps: 1,
        keyBlack: true
      });
      staticFrame.stop();
    } catch (_) {
      /* Ignore */
    }
  }

  let capIdx = 0;
  captionTimer = setInterval(() => {
    capIdx = (capIdx + 1) % CAPTIONS.length;
    captionEl.textContent = CAPTIONS[capIdx];
  }, short ? 420 : 850);

  const minWait = sleep(minMs);

  let taskFactory = taskPromise;
  while (true) {
    try {
      const [result] = await Promise.all([taskFactory(), minWait]);
      clearInterval(captionTimer);

      if (!reduced && window.gsap) {
        // Gentle toss wobble then scale down + split curtain open
        await new Promise((resolve) => {
          window.gsap
            .timeline({ onComplete: resolve })
            .to(bowlStage, { rotation: -6, duration: 0.12, ease: 'power1.inOut' })
            .to(bowlStage, { rotation: 6, duration: 0.14, ease: 'power1.inOut' })
            .to(bowlStage, { rotation: 0, scale: 0.88, opacity: 0, duration: 0.28, ease: 'power2.in' });
        });
      }

      if (spritePlayer) spritePlayer.stop();
      onSuccess(result);
      await playSplitCurtainReveal();
      return;
    } catch (err) {
      clearInterval(captionTimer);
      if (spritePlayer) spritePlayer.stop();

      // Vegetables tumble out on API failure
      if (!reduced && window.gsap) {
        window.gsap.to(bowlStage, { rotation: 10, y: 12, duration: 0.3, ease: 'power2.out' });
        garnishEls.forEach((node, idx) => {
          window.gsap.fromTo(
            node,
            { opacity: 1, x: (idx - 2.5) * 18, y: 0, scale: 1 },
            {
              x: (idx - 2.5) * 58,
              y: 170,
              rotation: (idx % 2 ? 1 : -1) * 160,
              opacity: 0,
              duration: 0.75,
              ease: 'power2.in'
            }
          );
        });
      }

      captionEl.textContent = 'Oops — kitchen spill!';
      errorMsgEl.textContent = err?.message || 'Unable to reach the Spring Boot server right now.';
      errorCard.hidden = false;

      // Wait for user to click Retry or Back
      const action = await new Promise((resolve) => {
        retryBtn.onclick = () => resolve('retry');
        editBtn.onclick = () => resolve('edit');
      });

      if (action === 'edit') {
        onEdit();
        return;
      }

      // Reset loader UI for retry
      errorCard.hidden = true;
      captionEl.textContent = CAPTIONS[0];
      if (window.gsap) window.gsap.set(bowlStage, { rotation: 0, y: 0, scale: 1, opacity: 1 });
      captionTimer = setInterval(() => {
        capIdx = (capIdx + 1) % CAPTIONS.length;
        captionEl.textContent = CAPTIONS[capIdx];
      }, 850);
    }
  }
}
