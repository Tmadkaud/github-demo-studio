// Opens a dedicated, visible Edge window (separate profile) so that the USER signs in himself.
// No credential is ever typed by this script: it only waits until a GitHub session exists.
//   node login.mjs <profile-dir> <start-url> [status-file]
// Example: node login.mjs %LOCALAPPDATA%\github-demo-studio\profiles\aniakea-eu https://aniakea-eu.ghe.com/ status.log
import { chromium } from './playwright.mjs';
import fs from 'node:fs';

const [, , PROFILE, URL, STATUS] = process.argv;
if (!PROFILE || !URL) throw new Error('usage: node login.mjs <profile-dir> <start-url> [status-file]');
const log = (m) => { const l = `${new Date().toISOString()} ${m}`; console.log(l); if (STATUS) fs.appendFileSync(STATUS, l + '\n'); };
const origin = new globalThis.URL(URL).origin;

const ctx = await chromium.launchPersistentContext(PROFILE, { channel: 'msedge', headless: false, viewport: null, args: ['--start-maximized'] });
const page = ctx.pages()[0] ?? (await ctx.newPage());
await page.goto(`${origin}/login?return_to=${encodeURIComponent(new globalThis.URL(URL).pathname)}`);
log(`login page opened for ${origin} (profile ${PROFILE})`);
const deadline = Date.now() + 45 * 60 * 1000;
let user = '';
while (Date.now() < deadline) {
  await page.waitForTimeout(3000);
  try {
    user = await page.evaluate(() => document.querySelector('meta[name="user-login"]')?.content || '');
    const url = page.url();
    if (user && url.startsWith(origin) && !/\/(login|session|sessions|sso)/.test(url)) break;
  } catch { /* navigating */ }
}
log(user ? `SIGNED IN as ${user}` : 'TIMEOUT (nobody signed in within 45 min)');
await ctx.close();
