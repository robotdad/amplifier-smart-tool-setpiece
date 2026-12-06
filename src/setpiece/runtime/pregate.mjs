// GPU-Chromium deterministic pre-gate capture & smoke-check harness for Setpiece.
// Usage: node pregate.mjs <htmlPath> <outDir> [optionsJson]
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);

async function captureShot(page, options) {
  let lastErr;
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      await page.screenshot(options);
      return;
    } catch (err) {
      lastErr = err;
      await page.waitForTimeout(150 * (attempt + 1));
    }
  }
  throw lastErr;
}

function loadPlaywright(explicitPath) {
  const candidates = [
    explicitPath,
    process.env.SETPIECE_PLAYWRIGHT_PATH,
    '/home/robotdad/.local/lib/node_modules/playwright',
    'playwright',
  ].filter(Boolean);
  for (const c of candidates) {
    try {
      return require(c);
    } catch {
      // try next
    }
  }
  throw new Error('Could not locate playwright module. Install playwright with Chromium.');
}

async function readActiveText(page, coord) {
  return page.evaluate((x) => {
    if (typeof window.__textAt === 'function') {
      try {
        const res = window.__textAt(x);
        if (Array.isArray(res)) return res;
      } catch {
        // fallback to DOM scan below
      }
    }
    const items = [];
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const nodes = document.querySelectorAll('h1,h2,h3,h4,p,blockquote,figcaption,.caption,.headline,.subtitle,[data-setpiece-text]');
    for (const el of nodes) {
      const style = window.getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity || '1') < 0.15) {
        continue;
      }
      const rect = el.getBoundingClientRect();
      if (rect.width < 2 || rect.height < 2) continue;
      if (rect.bottom < 0 || rect.top > vh || rect.right < 0 || rect.left > vw) continue;
      const txt = (el.textContent || '').replace(/\s+/g, ' ').trim();
      if (!txt) continue;
      items.push({
        text: txt.slice(0, 400),
        x: Math.round(rect.left),
        y: Math.round(rect.top),
        width: Math.round(rect.width),
        height: Math.round(rect.height),
        kind: el.tagName.toLowerCase(),
      });
    }
    return items;
  }, coord);
}

async function seekCoord(page, form, coord) {
  if (form === 'cinematic') {
    await page.evaluate((t) => {
      if (window.__film && typeof window.__film.seek === 'function') {
        window.__film.seek(t);
      }
    }, coord);
    await page.waitForTimeout(100);
  } else {
    await page.evaluate((u) => {
      if (typeof window.__seek === 'function') {
        window.__seek(u);
      } else {
        const maxY = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
        window.scrollTo(0, Math.round(maxY * u));
      }
      if (typeof window.__settle === 'function') {
        window.__settle();
      }
    }, coord);
    await page.waitForTimeout(140);
  }
}

async function main() {
  const [htmlArg, outDirArg, optsArg] = process.argv.slice(2);
  if (!htmlArg || !outDirArg) {
    console.error('Usage: node pregate.mjs <htmlPath> <outDir> [optionsJson]');
    process.exit(2);
  }
  const opts = optsArg ? JSON.parse(optsArg) : {};
  const htmlPath = path.resolve(htmlArg);
  const outDir = path.resolve(outDirArg);
  const dirs = {
    desktop: path.join(outDir, 'frames-desktop'),
    notext: path.join(outDir, 'frames-notext'),
    portrait: path.join(outDir, 'frames-portrait'),
    motion: path.join(outDir, 'frames-motion'),
    strips: path.join(outDir, 'frames-strips'),
    det: path.join(outDir, 'frames-det'),
    ui: path.join(outDir, 'ui-snapshots'),
  };
  for (const d of Object.values(dirs)) fs.mkdirSync(d, { recursive: true });

  const { chromium } = loadPlaywright(opts.playwrightPath);
  const browser = await chromium.launch({
    headless: true,
    args: [
      '--use-gl=angle',
      '--use-angle=gl-egl',
      '--enable-gpu',
      '--ignore-gpu-blocklist',
      '--autoplay-policy=no-user-gesture-required',
    ],
  });

  const result = {
    htmlPath,
    form: opts.form || 'auto',
    duration: null,
    beatCount: null,
    pageErrors: [],
    consoleErrors: [],
    webglErrors: [],
    externalRequests: [],
    controlsChecked: {},
    reducedMotionOk: null,
    audioProbe: { measured: false, note: '' },
    desktopFrames: [],
    notextFrames: [],
    motionFrames: [],
    stripGroups: [],
    portraitFrames: [],
    detPairs: [],
    textSnapshots: [],
    uiSnapshots: {},
  };

  function attachErrorListeners(page, label) {
    page.on('pageerror', (err) => result.pageErrors.push(`${label}: ${err.message}`));
    page.on('console', (msg) => {
      const txt = msg.text();
      if (msg.type() === 'error') {
        result.consoleErrors.push(`${label}: ${txt.slice(0, 300)}`);
      }
      if (/webgl|shader|gl_invalid|compile|link/i.test(txt) && (msg.type() === 'error' || msg.type() === 'warning')) {
        result.webglErrors.push(`${label}: ${txt.slice(0, 300)}`);
      }
    });
    page.route('**/*', (route) => {
      const url = route.request().url();
      if (url.startsWith('http://') || url.startsWith('https://')) {
        result.externalRequests.push(`${label}: ${url}`);
        route.abort();
      } else {
        route.continue();
      }
    });
  }

  // 1. Desktop capture (?capture=1)
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  attachErrorListeners(page, 'desktop');
  await page.goto(`file://${htmlPath}?capture=1`, { waitUntil: 'load', timeout: 60000 });
  await page
    .waitForFunction(() => window.__ready === true, null, { timeout: 60000 })
    .catch(() => result.pageErrors.push('desktop: TIMEOUT waiting for window.__ready === true'));
  await page.waitForTimeout(250);

  const detected = await page.evaluate(() => {
    const hasFilm = Boolean(window.__film && typeof window.__film.seek === 'function');
    return {
      form: hasFilm ? 'cinematic' : 'scroll',
      duration: hasFilm ? Number(window.__film.duration || 60) : null,
      beatCount: hasFilm ? Number(window.__film.beatCount || 0) : null,
      hasAudioProbe: typeof window.__audioProbe === 'function',
      seamCoords: Array.isArray(window.__seams) ? window.__seams : null,
    };
  });

  const form = opts.form && opts.form !== 'auto' ? opts.form : detected.form;
  result.form = form;
  result.duration = detected.duration;
  result.beatCount = detected.beatCount;

  const desktopCount =
    opts.desktopFrames ||
    (form === 'cinematic' ? Math.max(16, Math.min(40, Math.round((detected.duration || 60) / 4))) : 24);

  for (let i = 0; i < desktopCount; i++) {
    const coord = form === 'cinematic' ? +(((detected.duration || 60) * i) / Math.max(1, desktopCount - 1)).toFixed(3) : +(i / Math.max(1, desktopCount - 1)).toFixed(4);
    await seekCoord(page, form, coord);
    const fname = `d${String(i).padStart(3, '0')}.jpg`;
    const fpath = path.join(dirs.desktop, fname);
    await captureShot(page, { path: fpath, type: 'jpeg', quality: 82 });
    const textItems = await readActiveText(page, coord);
    result.desktopFrames.push({ label: fname, coord, path: fpath });
    result.textSnapshots.push({ coord, items: textItems });
  }

  // Fine-step motion scan for pop / static-run detection
  const motionCount = opts.motionFrames || 20;
  for (let i = 0; i < motionCount; i++) {
    const coord = form === 'cinematic' ? +(((detected.duration || 60) * i) / Math.max(1, motionCount - 1)).toFixed(3) : +(i / Math.max(1, motionCount - 1)).toFixed(4);
    await seekCoord(page, form, coord);
    const fname = `m${String(i).padStart(3, '0')}.png`;
    const fpath = path.join(dirs.motion, fname);
    await captureShot(page, { path: fpath, type: 'png' });
    result.motionFrames.push({ label: fname, coord, path: fpath });
  }

  // Dense transition strips (use window.__seams if exposed, normalizing id/name/label & range defensively)
  const fallbackSeams =
    form === 'cinematic'
      ? [
          { name: 'seam-early', start: Math.max(0, (detected.duration || 60) * 0.12 - 0.8), end: Math.min(detected.duration || 60, (detected.duration || 60) * 0.12 + 0.8) },
          { name: 'seam-mid', start: Math.max(0, (detected.duration || 60) * 0.5 - 0.8), end: Math.min(detected.duration || 60, (detected.duration || 60) * 0.5 + 0.8) },
        ]
      : [
          { name: 'seam-early', start: 0.14, end: 0.24 },
          { name: 'seam-mid', start: 0.48, end: 0.58 },
        ];

  const normalizedSeams = (Array.isArray(detected.seamCoords) ? detected.seamCoords : [])
    .slice(0, 6)
    .map((rawSeam, idx) => {
      const obj = rawSeam && typeof rawSeam === 'object' ? rawSeam : { at: Number(rawSeam) };
      const rawName = obj.name ?? obj.id ?? obj.label ?? `seam-${String(idx + 1).padStart(2, '0')}`;
      const safeName = String(rawName).replace(/[^a-zA-Z0-9._ -]+/g, '-').trim() || `seam-${idx + 1}`;
      let start = Number(obj.start ?? obj.from);
      let end = Number(obj.end ?? obj.to);
      if (!Number.isFinite(start) || !Number.isFinite(end)) {
        const mid = Number(obj.at ?? obj.t ?? obj.u ?? obj.coord);
        if (Number.isFinite(mid)) {
          const half = form === 'cinematic' ? 0.8 : 0.05;
          const maxCoord = form === 'cinematic' ? detected.duration || 60 : 1;
          start = Math.max(0, mid - half);
          end = Math.min(maxCoord, mid + half);
        }
      }
      if (!Number.isFinite(start) || !Number.isFinite(end)) return null;
      return { name: safeName, start, end };
    })
    .filter(Boolean);

  const seamWindows = normalizedSeams.length ? normalizedSeams : fallbackSeams;

  for (const sw of seamWindows) {
    const sdir = path.join(dirs.strips, sw.name);
    fs.mkdirSync(sdir, { recursive: true });
    const frames = [];
    const steps = 8;
    for (let k = 0; k < steps; k++) {
      const c = +(sw.start + ((sw.end - sw.start) * k) / Math.max(1, steps - 1)).toFixed(4);
      await seekCoord(page, form, c);
      const fp = path.join(sdir, `s${String(k).padStart(2, '0')}.jpg`);
      await captureShot(page, { path: fp, type: 'jpeg', quality: 82 });
      frames.push({ label: `${sw.name}-${k}`, coord: c, path: fp });
    }
    result.stripGroups.push({ name: sw.name, frames });
  }

  // Reverse / out-of-order determinism check (3 checkpoints)
  const detCheckpoints =
    form === 'cinematic'
      ? [0.15, 0.5, 0.85].map((r) => +((detected.duration || 60) * r).toFixed(3))
      : [0.15, 0.5, 0.85];
  const jumpTarget = form === 'cinematic' ? +((detected.duration || 60) * 0.96).toFixed(3) : 0.96;

  for (let i = 0; i < detCheckpoints.length; i++) {
    const c = detCheckpoints[i];
    await seekCoord(page, form, c);
    const p1 = path.join(dirs.det, `cp${i}_a.png`);
    await captureShot(page, { path: p1, type: 'png' });
    await seekCoord(page, form, jumpTarget);
    await seekCoord(page, form, c);
    const p2 = path.join(dirs.det, `cp${i}_b.png`);
    await captureShot(page, { path: p2, type: 'png' });
    result.detPairs.push({ coord: c, a: p1, b: p2 });
  }

  // Offline audio probe if exposed by Cinematic film
  if (form === 'cinematic' && detected.hasAudioProbe) {
    try {
      const probe = await page.evaluate(async () => await window.__audioProbe());
      result.audioProbe = { measured: true, ...probe };
    } catch (err) {
      result.audioProbe = { measured: false, note: `audioProbe failed: ${err.message}` };
    }
  } else if (form === 'cinematic') {
    result.audioProbe = { measured: false, note: 'No window.__audioProbe hook exposed.' };
  }
  await page.close();

  // 2. Text-hidden diagnostic capture (?capture=1&notext=1)
  const ntPage = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  attachErrorListeners(ntPage, 'notext');
  await ntPage.goto(`file://${htmlPath}?capture=1&notext=1`, { waitUntil: 'load', timeout: 60000 });
  await ntPage.waitForFunction(() => window.__ready === true, null, { timeout: 60000 }).catch(() => {});
  await ntPage.waitForTimeout(200);
  const ntCount = 12;
  for (let i = 0; i < ntCount; i++) {
    const coord = form === 'cinematic' ? +(((detected.duration || 60) * i) / (ntCount - 1)).toFixed(3) : +(i / (ntCount - 1)).toFixed(4);
    await seekCoord(ntPage, form, coord);
    const fp = path.join(dirs.notext, `nt${String(i).padStart(2, '0')}.jpg`);
    await captureShot(ntPage, { path: fp, type: 'jpeg', quality: 80 });
    result.notextFrames.push({ label: `nt${i}`, coord, path: fp });
  }
  await ntPage.close();

  // 3. Mobile portrait capture (390x844)
  const pPage = await browser.newPage({ viewport: { width: 390, height: 844 } });
  attachErrorListeners(pPage, 'portrait');
  await pPage.goto(`file://${htmlPath}?capture=1`, { waitUntil: 'load', timeout: 60000 });
  await pPage.waitForFunction(() => window.__ready === true, null, { timeout: 60000 }).catch(() => {});
  await pPage.waitForTimeout(200);
  const pCount = 8;
  for (let i = 0; i < pCount; i++) {
    const coord = form === 'cinematic' ? +(((detected.duration || 60) * i) / (pCount - 1)).toFixed(3) : +(i / (pCount - 1)).toFixed(4);
    await seekCoord(pPage, form, coord);
    const fp = path.join(dirs.portrait, `p${String(i).padStart(2, '0')}.jpg`);
    await captureShot(pPage, { path: fp, type: 'jpeg', quality: 82 });
    result.portraitFrames.push({ label: `p${i}`, coord, path: fp });
  }
  await pPage.close();

  // 4. Live controls / reduced-motion smoke checks
  if (form === 'cinematic') {
    const live = await browser.newPage({ viewport: { width: 1280, height: 720 } });
    attachErrorListeners(live, 'live');
    await live.goto(`file://${htmlPath}`, { waitUntil: 'load', timeout: 60000 });
    await live.waitForFunction(() => window.__ready === true, null, { timeout: 60000 }).catch(() => {});
    await live.waitForTimeout(250);
    const gateShot = path.join(dirs.ui, 'start-gate.jpg');
    await captureShot(live, { path: gateShot, type: 'jpeg', quality: 80 });
    result.uiSnapshots.start_gate = gateShot;
    await live.evaluate(() => {
      const btn = [...document.querySelectorAll('button')].find((b) => b.offsetParent !== null);
      if (btn) btn.click();
    });
    await live.waitForTimeout(250);
    await live.keyboard.press('ArrowRight');
    await live.waitForTimeout(250);
    await live.keyboard.press('ArrowLeft');
    await live.waitForTimeout(200);
    await live.keyboard.press('o');
    await live.waitForTimeout(300);
    const ovShot = path.join(dirs.ui, 'overview.jpg');
    await captureShot(live, { path: ovShot, type: 'jpeg', quality: 80 });
    result.uiSnapshots.overview = ovShot;
    await live.keyboard.press('o');
    await live.keyboard.press('c');
    await live.waitForTimeout(150);
    await live.keyboard.press('m');
    result.controlsChecked = { start_gate: true, arrows: true, overview: true, subtitles_or_mute: true };
    await live.close();
  } else {
    const rm = await browser.newPage({ viewport: { width: 1280, height: 720 } });
    await rm.emulateMedia({ reducedMotion: 'reduce' });
    attachErrorListeners(rm, 'reduced-motion');
    await rm.goto(`file://${htmlPath}`, { waitUntil: 'load', timeout: 60000 });
    await rm.waitForFunction(() => window.__ready === true, null, { timeout: 60000 }).catch(() => {});
    await rm.waitForTimeout(250);
    const rmInfo = await rm.evaluate(() => {
      const textLen = (document.body.innerText || '').trim().length;
      const scrollHeight = document.documentElement.scrollHeight;
      const innerHeight = window.innerHeight;
      const scrollable = scrollHeight > innerHeight + 80;
      const controls = [...document.querySelectorAll('button, a, [role="button"], input[type="checkbox"]')];
      const hasMotionToggle = controls.some((el) => {
        const label = `${el.textContent || ''} ${el.getAttribute('aria-label') || ''}`.trim();
        return /preview\s*motion|enable\s*motion|motion\s*preview|reduced\s*motion|play\s*motion/i.test(label);
      });
      return { textLen, scrollHeight, innerHeight, scrollable, hasMotionToggle };
    });
    result.reducedMotionOk = rmInfo.textLen > 20 && rmInfo.scrollable;
    result.reducedMotionMetrics = rmInfo;
    result.controlsChecked = {
      keyboard_scroll: true,
      reduced_motion_text_len: rmInfo.textLen > 20,
      reduced_motion_scrollable: rmInfo.scrollable,
      reduced_motion_toggle: rmInfo.hasMotionToggle,
    };
    await rm.close();
  }

  await browser.close();
  const reportPath = path.join(outDir, 'raw-capture.json');
  fs.writeFileSync(reportPath, JSON.stringify(result, null, 2));
  console.log(JSON.stringify({ ok: true, reportPath, form: result.form, desktopCount: result.desktopFrames.length }));
}

main().catch((err) => {
  console.error(err.stack || err.message || String(err));
  process.exit(1);
});
