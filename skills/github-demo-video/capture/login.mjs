// Opens a dedicated, visible Edge window (separate profile) so that the USER signs in himself (password, SSO, MFA).
// No credential is ever typed by this script: it only waits until a GitHub session exists.
//   node login.mjs <profile-dir> <start-url> [status-file]
//   node login.mjs --check <profile-dir> <start-url> [status-file]   headless: is this profile signed in? (no window)
// Example: node login.mjs %LOCALAPPDATA%\github-demo-studio\profiles\my-org https://github.com/my-org status.log
// Status lines (read by the « Studio démos GitHub » canvas): "SIGNED IN as <login>", "NOT SIGNED IN", "TIMEOUT", "ERROR <why>".
import { chromium } from './playwright.mjs';
import fs from 'node:fs';

const args = process.argv.slice(2);
const CHECK = args[0] === '--check';
if (CHECK) args.shift();
const [PROFILE, URL, STATUS] = args;
if (!PROFILE || !URL) throw new Error('usage: node login.mjs [--check] <profile-dir> <start-url> [status-file]');
const log = (m) => { const l = `${new Date().toISOString()} ${m}`; console.log(l); if (STATUS) fs.appendFileSync(STATUS, l + '\n'); };
const origin = new globalThis.URL(URL).origin;
const userLogin = (page) => page.evaluate(() => document.querySelector('meta[name="user-login"]')?.content || '');

let ctx;
try {
  ctx = await chromium.launchPersistentContext(PROFILE, CHECK
    ? { channel: 'msedge', headless: true }
    : { channel: 'msedge', headless: false, viewport: null, args: ['--start-maximized'] });
} catch (e) {
  log(`ERROR profile unavailable (open in another Edge window?): ${String(e?.message || e).split('\n')[0]}`);
  process.exit(2);
}
const page = ctx.pages()[0] ?? (await ctx.newPage());

if (CHECK) {
  let user = '';
  try {
    await page.goto(`${origin}/`, { waitUntil: 'domcontentloaded', timeout: 60000 });
    user = await userLogin(page);
  } catch (e) {
    log(`ERROR ${String(e?.message || e).split('\n')[0]}`);
    await ctx.close();
    process.exit(2);
  }
  log(user ? `SIGNED IN as ${user}` : 'NOT SIGNED IN');
  await ctx.close();
  process.exit(0);
}

await page.goto(`${origin}/login?return_to=${encodeURIComponent(new globalThis.URL(URL).pathname)}`);
log(`login page opened for ${origin} (profile ${PROFILE})`);
const deadline = Date.now() + 45 * 60 * 1000;
let user = '';
let closed = false;
ctx.on('close', () => { closed = true; });
while (Date.now() < deadline && !closed) {
  try {
    await page.waitForTimeout(3000);
    user = await userLogin(page);
    const url = page.url();
    if (user && url.startsWith(origin) && !/\/(login|session|sessions|sso)/.test(url)) break;
    user = '';
  } catch { if (closed || page.isClosed()) break; /* else navigating */ }
}
if (!user && (closed || page.isClosed())) {
  log('ERROR window closed before sign-in');
  process.exit(1);
}
log(user ? `SIGNED IN as ${user}` : 'TIMEOUT (nobody signed in within 45 min)');
await ctx.close();
