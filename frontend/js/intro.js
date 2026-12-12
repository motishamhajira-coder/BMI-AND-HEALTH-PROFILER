/**
 * NutriPlate — intro.js
 * Generic sprite frame player + Screen 1 Apple Burst intro animation.
 *
 * Sprite sheet configuration (read automatically from naturalWidth / naturalHeight):
 *   apple_sprites.webp : 4 cols x 4 rows = 16 frames (1265 x 1243 px)
 *     - Frames 0..2  : whole red apple (idle / drop / squash)
 *     - Frames 3..15 : cracking & bursting outward
 *   salad_sprites.webp : 6 cols x 4 rows = 24 frames (1536 x 1024 px, 256 x 256 per frame)
 */

const processedSheetCache = new Map();

export function prefersReducedMotion() {
  return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.decoding = 'async';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(`Failed to load sprite: ${src}`));
    img.src = src;
  });
}

/**
 * Converts near-black sprite backgrounds (#000000) to smooth alpha once per sheet
 * so opaque black-studio sprites composite cleanly on NutriPlate's warm cream canvas.
 */
function prepareKeyedCanvas(img, src) {
  if (processedSheetCache.has(src)) return processedSheetCache.get(src);

  const canvas = document.createElement('canvas');
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  ctx.drawImage(img, 0, 0);

  const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const data = imageData.data;

  // Thresholds tuned to preserve dark red apple shading while removing pure black studio matte
  const lowCut = 12;
  const highCut = 34;

  for (let i = 0; i < data.length; i += 4) {
    const r = data[i];
    const g = data[i + 1];
    const b = data[i + 2];
    const maxC = r > g ? (r > b ? r : b) : (g > b ? g : b);

    if (maxC <= lowCut) {
      data[i + 3] = 0;
    } else if (maxC < highCut) {
      const alphaNorm = (maxC - lowCut) / (highCut - lowCut);
      data[i + 3] = Math.round(alphaNorm * 255);
      // Un-premultiply edge against black to avoid dark fringe on cream
      const inv = 1 / Math.max(alphaNorm, 0.15);
      data[i] = Math.min(255, Math.round(r * inv));
      data[i + 1] = Math.min(255, Math.round(g * inv));
      data[i + 2] = Math.min(255, Math.round(b * inv));
    }
  }

  ctx.putImageData(imageData, 0, 0);
  processedSheetCache.set(src, canvas);
  return canvas;
}

/**
 * Generic sprite frame player.
 * Supports <canvas> (recommended, supports black-keying) or HTML elements (CSS background steps).
 *
 * @param {HTMLElement|HTMLCanvasElement} element
 * @param {Object} opts
 * @param {string} opts.src
 * @param {number} opts.frames Total frame count in sheet
 * @param {number} [opts.cols] Columns in sheet (defaults to frames for single-row sheets)
 * @param {number} [opts.rows] Rows in sheet (defaults to 1)
 * @param {number} [opts.fps=18] Playback framerate
 * @param {boolean} [opts.loop=false]
 * @param {number} [opts.startFrame=0]
 * @param {number} [opts.endFrame]
 * @param {boolean} [opts.keyBlack=true] Remove solid black backdrop onto transparent canvas
 * @param {Function} [opts.onFrame]
 * @param {Function} [opts.onComplete]
 * @returns {Promise<{ stop: Function, seek: Function, totalFrames: number }>}
 */
export async function playSprite(element, opts) {
  const {
    src,
    frames,
    cols = frames,
    rows = 1,
    fps = 18,
    loop = false,
    startFrame = 0,
    endFrame = frames - 1,
    keyBlack = true,
    onFrame,
    onComplete
  } = opts;

  const img = await loadImage(src);
  const frameW = img.naturalWidth / cols;
  const frameH = img.naturalHeight / rows;
  const sourceSurface = keyBlack && element instanceof HTMLCanvasElement
    ? prepareKeyedCanvas(img, src)
    : img;

  let rafId = 0;
  let stopped = false;
  let current = startFrame;
  let lastTick = performance.now();
  const frameDuration = 1000 / fps;

  function drawFrame(index) {
    const clamped = Math.max(0, Math.min(frames - 1, index));
    const col = clamped % cols;
    const row = Math.floor(clamped / cols);
    const sx = col * frameW;
    const sy = row * frameH;

    if (element instanceof HTMLCanvasElement) {
      const ctx = element.getContext('2d');
      ctx.clearRect(0, 0, element.width, element.height);
      const scale = Math.min(element.width / frameW, element.height / frameH);
      const dw = frameW * scale;
      const dh = frameH * scale;
      const dx = (element.width - dw) / 2;
      const dy = (element.height - dh) / 2;
      ctx.drawImage(sourceSurface, sx, sy, frameW, frameH, dx, dy, dw, dh);
    } else {
      element.style.backgroundImage = `url("${src}")`;
      element.style.backgroundSize = `${cols * 100}% ${rows * 100}%`;
      const posX = cols > 1 ? (col / (cols - 1)) * 100 : 0;
      const posY = rows > 1 ? (row / (rows - 1)) * 100 : 0;
      element.style.backgroundPosition = `${posX}% ${posY}%`;
    }

    if (onFrame) onFrame(clamped);
  }

  drawFrame(startFrame);

  function tick(now) {
    if (stopped) return;
    if (now - lastTick >= frameDuration) {
      lastTick = now;
      if (current < endFrame) {
        current += 1;
        drawFrame(current);
      } else if (loop) {
        current = startFrame;
        drawFrame(current);
      } else {
        stopped = true;
        if (onComplete) onComplete();
        return;
      }
    }
    rafId = requestAnimationFrame(tick);
  }

  rafId = requestAnimationFrame(tick);

  return {
    totalFrames: frames,
    seek: (frameIndex) => drawFrame(frameIndex),
    stop: () => {
      stopped = true;
      cancelAnimationFrame(rafId);
    }
  };
}

export async function preloadAllSprites(onProgress) {
  const sprites = [
    { src: 'assets/animations/apple_sprites.webp', keyBlack: true },
    { src: 'assets/animations/salad_sprites.webp', keyBlack: true }
  ];
  let loaded = 0;
  await Promise.all(
    sprites.map(async (item) => {
      const img = await loadImage(item.src);
      if (item.keyBlack) prepareKeyedCanvas(img, item.src);
      loaded += 1;
      if (onProgress) onProgress(loaded, sprites.length);
    })
  );
}

function spawnBurstParticles(container, isMobile) {
  container.innerHTML = '';
  const count = isMobile ? 12 : 24;
  const palette = ['#F2795B', '#8BAE8F', '#2F4A3A', '#D94B38'];
  const tl = window.gsap ? window.gsap.timeline() : null;

  for (let i = 0; i < count; i += 1) {
    const el = document.createElement('span');
    el.className = 'burst-particle';
    const isLeaf = i % 4 === 0;
    const size = isLeaf ? 16 : 8 + (i % 4) * 3;
    const color = palette[i % palette.length];

    if (isLeaf) {
      el.innerHTML = `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="${color}"><path d="M4 20C4 11 11 4 20 4c0 9-7 16-16 16z"/></svg>`;
    } else {
      el.style.width = `${size}px`;
      el.style.height = `${size}px`;
      el.style.borderRadius = i % 3 === 0 ? '4px' : '50%';
      el.style.backgroundColor = color;
    }

    container.appendChild(el);

    if (tl) {
      const angle = (i / count) * Math.PI * 2 + (Math.random() - 0.5) * 0.4;
      const dist = (isMobile ? 95 : 155) + Math.random() * 140;
      const tx = Math.cos(angle) * dist;
      const ty = Math.sin(angle) * dist - 30;
      const rot = (Math.random() - 0.5) * 340;

      tl.fromTo(
        el,
        { x: 0, y: 0, scale: 0.3, opacity: 1, rotation: 0 },
        {
          x: tx,
          y: ty + 95,
          scale: 1,
          rotation: rot,
          opacity: 0,
          duration: 0.95 + Math.random() * 0.3,
          ease: 'power2.out'
        },
        0
      );
    }
  }
}

/**
 * Plays Screen 1 Apple Burst intro and invokes onDone when complete or skipped.
 */
export async function playIntroSequence({ onDone }) {
  const screen = document.getElementById('screen-intro');
  const canvas = document.getElementById('intro-apple-canvas');
  const spriteWrap = document.getElementById('intro-sprite-wrap');
  const titleWrap = document.getElementById('intro-title-wrap');
  const particlesLayer = document.getElementById('intro-particles');
  const preloadStatus = document.getElementById('intro-preload-status');
  const skipBtn = document.getElementById('btn-skip-intro');

  let finished = false;
  let activePlayer = null;
  let masterTl = null;

  const finish = () => {
    if (finished) return;
    finished = true;
    if (activePlayer) activePlayer.stop();
    if (masterTl) masterTl.kill();
    particlesLayer.innerHTML = '';
    if (window.gsap) {
      window.gsap.set(screen, { clearProps: 'clipPath,opacity' });
      window.gsap.set(spriteWrap, { clearProps: 'transform,opacity' });
    }
    onDone();
  };

  skipBtn.onclick = finish;

  try {
    await preloadAllSprites();
  } catch (_) {
    /* Non-blocking if a sprite fails to load */
  }
  preloadStatus.hidden = true;

  if (prefersReducedMotion() || !window.gsap) {
    try {
      const idle = await playSprite(canvas, {
        src: 'assets/animations/apple_sprites.webp',
        frames: 16,
        cols: 4,
        rows: 4,
        startFrame: 0,
        endFrame: 0,
        fps: 1,
        keyBlack: true
      });
      idle.stop();
    } catch (_) {
      /* Ignore */
    }
    titleWrap.style.opacity = '1';
    setTimeout(finish, 900);
    return;
  }

  // Show idle apple frame 0 before dropping in
  try {
    activePlayer = await playSprite(canvas, {
      src: 'assets/animations/apple_sprites.webp',
      frames: 16,
      cols: 4,
      rows: 4,
      startFrame: 0,
      endFrame: 2,
      fps: 5,
      loop: false,
      keyBlack: true
    });
  } catch (_) {
    finish();
    return;
  }

  const gsap = window.gsap;
  const isMobile = window.innerWidth < 768;

  masterTl = gsap.timeline({ onComplete: finish });

  // 1. Apple drops in from above with soft bounce (0.6s) + title fades in
  masterTl
    .fromTo(
      spriteWrap,
      { y: -120, scale: 0.78, opacity: 0 },
      { y: 0, scale: 1, opacity: 1, duration: 0.6, ease: 'bounce.out' }
    )
    .to(titleWrap, { opacity: 1, y: 0, duration: 0.45, ease: 'power2.out' }, 0.28)
    // 2. Anticipation wobble / squash (0.3s)
    .to(spriteWrap, { scaleX: 1.12, scaleY: 0.88, duration: 0.16, ease: 'power2.in' }, 0.82)
    .to(spriteWrap, { scaleX: 0.95, scaleY: 1.07, duration: 0.14, ease: 'power2.out' })
    .to(spriteWrap, { scaleX: 1, scaleY: 1, duration: 0.1 })
    // 3. Burst sprite + outward particles
    .add(() => {
      if (activePlayer) activePlayer.stop();
      playSprite(canvas, {
        src: 'assets/animations/apple_sprites.webp',
        frames: 16,
        cols: 4,
        rows: 4,
        startFrame: 3,
        endFrame: 15,
        fps: 18,
        loop: false,
        keyBlack: true
      }).then((player) => {
        activePlayer = player;
      });
      spawnBurstParticles(particlesLayer, isMobile);
    }, 1.25)
    // 4. Radial clip-path burst flash reveals the kraft menu board behind it
    .fromTo(
      screen,
      { clipPath: 'circle(100% at 50% 50%)' },
      { clipPath: 'circle(0% at 50% 50%)', duration: 0.75, ease: 'power3.inOut' },
      2.05
    );
}
