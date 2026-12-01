// JSON-driven filming: node tour.mjs <tour.json>   (GDS_PROJECT etc.: see capture.mjs)
// { "clip": "s1_trigger", "timeout": 8000, "lead": 2000, "tail": 1500,
//   "pre":   [steps run before recording starts],
//   "steps": [ {"goto": url, "wait": 3000}, {"scroll": 600, "ms": 1500}, {"scrollTo": "text", "offset": 150},
//              {"hover": "text"}, {"click": "text"}, {"clickRole": ["button", "Name"]}, {"clickSel": "css"},
//              {"type": ["css", "text"]}, {"wheel": [x, y, dy, n], "every": 80}, {"key": "Escape"}, {"wait": 2000},
//              {"shot": "x.png"} ] }
// The first "goto" runs before recording (no loading screen in the clip). A missing target is logged and
// skipped (8 s timeout) unless the step has "required": true. Output: <project>/clips/<clip>.mp4.
import { openBrowser, record, clickVisibly, typeVisibly, sleep, ROOT, shot, log, smoothScrollTo, scrollToLocator } from './capture.mjs';
import fs from 'node:fs';
import path from 'node:path';

const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const { ctx, page } = await openBrowser({ headless: spec.headless ?? true, dark: spec.dark ?? true });
page.setDefaultTimeout(spec.timeout ?? 8000);
let stop = null;

async function runStep(s) {
  if (s.goto) { try { await page.goto(s.goto, { waitUntil: 'load', timeout: 45000 }); } catch { /* navigation interrupted */ } await sleep(s.wait ?? 3500); }
  else if (s.scroll !== undefined) { await smoothScrollTo(page, s.scroll, s.ms ?? 1500); await sleep(s.wait ?? 1200); }
  else if (s.scrollTo) { await scrollToLocator(page, page.getByText(s.scrollTo, { exact: !!s.exact }).first(), { offset: s.offset ?? 150, ms: s.ms ?? 1800 }); await sleep(s.wait ?? 1500); }
  else if (s.hover) {
    const l = page.getByText(s.hover, { exact: !!s.exact }).first();
    const b = await l.boundingBox();
    if (b) await page.mouse.move(b.x + Math.min(60, b.width / 2), b.y + b.height / 2, { steps: 22 });
    await sleep(s.wait ?? 1400);
  }
  else if (s.click) { await clickVisibly(page, page.getByText(s.click, { exact: !!s.exact }).first()); await sleep(s.wait ?? 2500); }
  else if (s.clickRole) { await clickVisibly(page, page.getByRole(s.clickRole[0], { name: s.clickRole[1], exact: !!s.exact }).first()); await sleep(s.wait ?? 2500); }
  else if (s.clickSel) { await clickVisibly(page, page.locator(s.clickSel).first()); await sleep(s.wait ?? 2500); }
  else if (s.type) { await typeVisibly(page.locator(s.type[0]).first(), s.type[1], s.delay ?? 35); await sleep(s.wait ?? 1000); }
  else if (s.key) { await page.keyboard.press(s.key); await sleep(s.wait ?? 800); }
  else if (s.wheel) {
    const [x, y, dy, n] = s.wheel;
    await page.mouse.move(x, y, { steps: 12 });
    for (let i = 0; i < n; i++) { await page.mouse.wheel(0, dy); await sleep(s.every ?? 80); }
    await sleep(s.wait ?? 1200);
  }
  else if (s.wait) { await sleep(s.wait); }
  if (s.shot) await shot(page, path.join(ROOT, 'shots', s.shot));
}

try {
  const steps = [...spec.steps];
  if (steps[0]?.goto) {
    await page.goto(steps[0].goto, { waitUntil: 'load', timeout: 45000 });
    await sleep(steps[0].wait ?? 3500);
    if (spec.requireLogin !== false) {
      const user = await page.evaluate(() => document.querySelector('meta[name="user-login"]')?.content || '');
      if (!user) throw new Error('Edge profile not signed in to this GitHub host: run login.mjs (the user signs in himself)');
      log(`${spec.clip}: signed in as ${user}`);
    }
    for (const t of ['Dismiss']) {
      const b = page.getByRole('button', { name: t }).first();
      if (await b.isVisible().catch(() => false)) await b.click().catch(() => {});
    }
    steps.shift();
  }
  for (const s of spec.pre ?? []) {
    try { await runStep(s); } catch (err) { log(`${spec.clip} pre-step skipped: ${String(err.message).split('\n')[0]}`); }
  }
  stop = await record(page, spec.clip);
  await sleep(spec.lead ?? 2000);
  for (const s of steps) {
    try {
      await runStep(s);
    } catch (err) {
      log(`${spec.clip} step skipped ${JSON.stringify(s).slice(0, 120)}: ${String(err.message).split('\n')[0]}`);
      if (s.required) throw err;
    }
  }
  await sleep(spec.tail ?? 1500);
} finally {
  if (stop) await stop(path.join(ROOT, 'clips', `${spec.clip}.mp4`));
  await ctx.close();
}
