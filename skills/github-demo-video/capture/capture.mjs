// Headless capture library (Microsoft Edge + Playwright) to film GitHub with a signed-in profile.
// Frames come from page.screencast (timestamped JPEG), then are encoded to a constant-rate H.264 clip.
//
// Configuration (environment variables, set by the agent before running tour.mjs):
//   GDS_PROJECT  project folder (clips/, shots/, build/frames/)          required
//   GDS_ENV      environment id (profile folder name), e.g. bassoon       default "default"
//   GDS_PROFILE  Edge profile dir (default %LOCALAPPDATA%\github-demo-studio\profiles\<GDS_ENV>)
//   GDS_HOST     GitHub host, e.g. github.com or aniakea-eu.ghe.com       default github.com
//   GDS_FFMPEG   ffmpeg.exe (default: the Remotion engine's ffmpeg)
// Recording: viewport 1440x900 at DPR 4/3 -> 1920x1200 frames (16:10), dark theme, en-US UI.
// GitHub staff/internal UI is always hidden (staff bar, footer, "Staff" badges): never film internal UI.
import { chromium } from './playwright.mjs';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const LOCAL = process.env.LOCALAPPDATA || path.join(process.env.USERPROFILE || '.', 'AppData', 'Local');
export const ROOT = process.env.GDS_PROJECT;
if (!ROOT) throw new Error('GDS_PROJECT (project folder) is not set');
export const ENV_ID = process.env.GDS_ENV || 'default';
export const PROFILE = process.env.GDS_PROFILE || path.join(LOCAL, 'github-demo-studio', 'profiles', ENV_ID);
export const HOST = process.env.GDS_HOST || 'github.com';
export const FFMPEG = process.env.GDS_FFMPEG || path.join(LOCAL, 'github-demo-studio', 'engine', 'node_modules', '@remotion', 'compositor-win32-x64-msvc', 'ffmpeg.exe');
export const FFPROBE = path.join(path.dirname(FFMPEG), 'ffprobe.exe');
export const VIEW = { width: 1440, height: 900 };
export const DPR = 4 / 3;
export const OUT = { width: 1920, height: 1200 };
export const HIDE_CSS = '[class*="staffbar"],footer,.footer,button[aria-label^="Staff"],[aria-label^="Staff:"]{display:none!important}';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export { sleep };

export function log(msg) {
  const line = `${new Date().toISOString()} ${msg}`;
  console.log(line);
  fs.mkdirSync(path.join(ROOT, 'build'), { recursive: true });
  fs.appendFileSync(path.join(ROOT, 'build', 'capture.log'), line + '\n');
}

export async function openBrowser({ headless = true, dark = true } = {}) {
  const ctx = await chromium.launchPersistentContext(PROFILE, {
    channel: 'msedge',
    headless,
    viewport: VIEW,
    deviceScaleFactor: DPR,
    colorScheme: dark ? 'dark' : 'light',
    locale: 'en-US',
    args: ['--hide-scrollbars', '--disable-features=Translate'],
  });
  const page = ctx.pages()[0] ?? (await ctx.newPage());
  page.setDefaultTimeout(45000);
  const hide = (css) => {
    const add = () => {
      try {
        if (document.getElementById('__gds_hide')) return;
        const host = document.head || document.documentElement;
        if (!host) return;
        const s = document.createElement('style');
        s.id = '__gds_hide';
        s.textContent = css;
        host.appendChild(s);
      } catch { /* document not ready */ }
    };
    document.addEventListener('DOMContentLoaded', add);
    new MutationObserver(add).observe(document, { childList: true, subtree: true });
    add();
  };
  await ctx.addInitScript(hide, HIDE_CSS);
  await page.addInitScript(hide, HIDE_CSS);
  return { ctx, page };
}

export async function ensureSignedIn(page, url = `https://${HOST}/`) {
  await page.goto(url, { waitUntil: 'domcontentloaded' });
  const user = await page.evaluate(() => document.querySelector('meta[name="user-login"]')?.content || '');
  if (!user) throw new Error(`Profile ${PROFILE} is not signed in to ${HOST}: run login.mjs first (the user signs in himself)`);
  return user;
}

// Starts recording; returns stop(outMp4) which encodes the clip and returns its duration (s).
export async function record(page, name, { actions = true, quality = 88 } = {}) {
  const dir = path.join(ROOT, 'build', 'frames', name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  const frames = [];
  let n = 0;
  const t0 = Date.now();
  await page.screencast.start({
    size: OUT,
    quality,
    fps: 30,
    onFrame: ({ data }) => {
      const f = path.join(dir, `f${String(n++).padStart(6, '0')}.jpg`);
      fs.writeFileSync(f, data);
      frames.push({ f, t: Date.now() - t0 });
    },
  });
  let deco = null;
  if (actions) {
    deco = await page.screencast.showActions({
      cursor: 'pointer',
      duration: 700,
      style: { highlight: 'outline: 3px solid #2dd4bf; border-radius: 6px; background: rgba(45, 212, 191, .10)', title: 'display: none' },
    });
  }
  return async function stop(outMp4) {
    const tEnd = Date.now() - t0;
    await page.screencast.stop();
    try { deco?.[Symbol.dispose]?.(); } catch { /* ignore */ }
    if (!frames.length) throw new Error('No frame captured for ' + name);
    const lines = [];
    for (let i = 0; i < frames.length; i++) {
      const next = i + 1 < frames.length ? frames[i + 1].t : tEnd;
      lines.push(`file '${frames[i].f.replace(/\\/g, '/')}'`, `duration ${(Math.max(1, next - frames[i].t) / 1000).toFixed(3)}`);
    }
    lines.push(`file '${frames[frames.length - 1].f.replace(/\\/g, '/')}'`);
    const list = path.join(dir, 'list.txt');
    fs.writeFileSync(list, lines.join('\n'));
    fs.mkdirSync(path.dirname(outMp4), { recursive: true });
    const r = spawnSync(FFMPEG, ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', list,
      '-vf', `scale=${OUT.width}:${OUT.height}:flags=lanczos,format=yuv420p`, '-r', '30', '-fps_mode', 'cfr',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-movflags', '+faststart', outMp4], { encoding: 'utf8' });
    if (r.status !== 0) throw new Error('ffmpeg: ' + r.stderr);
    fs.rmSync(dir, { recursive: true, force: true });
    log(`clip ${path.basename(outMp4)}: ${(tEnd / 1000).toFixed(1)} s, ${frames.length} frames`);
    return tEnd / 1000;
  };
}

export async function smoothScrollTo(page, y, ms = 1200) {
  await page.evaluate(async ({ y, ms }) => {
    const start = window.scrollY;
    const dist = y - start;
    const t0 = performance.now();
    await new Promise((res) => {
      function step(now) {
        const k = Math.min(1, (now - t0) / ms);
        const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
        window.scrollTo(0, start + dist * e);
        if (k < 1) requestAnimationFrame(step); else res();
      }
      requestAnimationFrame(step);
    });
  }, { y, ms });
}

export async function scrollToLocator(page, locator, { offset = 140, ms = 1200 } = {}) {
  const box = await locator.boundingBox();
  if (!box) return;
  const y = await page.evaluate(() => window.scrollY);
  await smoothScrollTo(page, Math.max(0, y + box.y - offset), ms);
}

export async function clickVisibly(page, locator, { pause = 500 } = {}) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (box) await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 25 });
  await sleep(pause);
  await locator.click();
}

export async function typeVisibly(locator, text, delay = 35) {
  await locator.click();
  await locator.pressSequentially(text, { delay });
}

export async function shot(page, file, opts = {}) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  await page.screenshot({ path: file, ...opts });
  return file;
}
