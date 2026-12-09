# NutriPlate — Frontend Documentation

NutriPlate is a responsive, food-themed frontend for the **Personal BMI & Health Profiler** Spring Boot REST API, built with **HTML5, CSS3, Vanilla ES6 Modules, GSAP 3, and Chart.js 4** (lazy-loaded on the results screen).

---

## 1. Serving from Spring Boot

This repository is already configured in `src/main/resources/application.properties` to serve `frontend/` directly:

```properties
spring.web.resources.static-locations=classpath:/static/,file:frontend/
```

And `WebAssetsConfig.java` serves `/assets/**` from `file:frontend/assets/` (with fallback to `file:assets/` and `classpath:/static/assets/`).

To package the frontend inside a standalone Spring Boot JAR (`src/main/resources/static/`), copy the contents of `frontend/` into `src/main/resources/static/`:

```bash
# From the project root
mkdir -p src/main/resources/static
cp -r frontend/* src/main/resources/static/
mvn spring-boot:run
```

Then open `http://localhost:8080`.

---

## 2. Switching Between Real Spring Boot API & Mock Demo Mode

At the top of `frontend/js/app.js`:

```js
export const CONFIG = {
  API_BASE_URL: (window.location.protocol.startsWith('http') && window.location.port === '8080')
    ? ''
    : 'http://localhost:8080',
  USE_MOCK: false,
  REQUEST_TIMEOUT_MS: 12000
};
```

- **Real Spring Boot API**: Set `USE_MOCK: false` (default) and run `mvn spring-boot:run`.
- **Standalone Offline / Mock Demo**: Set `USE_MOCK: true` to use `js/mockApi.js` without starting Java.

---

## 3. Sprite Sheet Player (`playSprite`)

The generic frame player in `frontend/js/intro.js` reads `naturalWidth` and `naturalHeight` from the loaded sprite image automatically:

```js
playSprite(canvasElement, {
  src: 'assets/animations/apple_sprites.webp',
  frames: 16,      // total frames
  cols: 4,         // grid columns (defaults to `frames` for 1-row sheets)
  rows: 4,         // grid rows (defaults to 1)
  fps: 18,
  loop: false,
  startFrame: 3,
  endFrame: 15,
  keyBlack: true   // removes solid black matte onto cream background
});
```

Current sprite sheets in `frontend/assets/animations/`:
- `apple_sprites.webp`: `4 × 4` grid (`16` frames, `1265 × 1243 px`)
- `salad_sprites.webp`: `6 × 4` grid (`24` frames, `1536 × 1024 px`)

---

## 4. Customizing Theme Colors

All palette tokens live at the top of `frontend/css/theme.css`:

```css
:root {
  --forest: #2F4A3A;
  --cream: #F3EBD0;
  --coral: #F2795B;
  --sage: #8BAE8F;
  --kraft: #C9A876;
  --charcoal: #2B2B2B;
  --white-soft: #FFFDF7;
}
```

Edit any token in `:root` to restyle the entire app without touching component CSS.
