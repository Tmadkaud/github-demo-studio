// Records ONE desktop window from a dedicated Edge window (browser screen capture, no sound), with no picker and
// nobody at the keyboard: Edge starts with --auto-select-desktop-capture-source="<exact window title>" and selects
// that window itself (never the entire screen: with no window of that exact title, the start fails after 20 s).
//
//   node window_rec.mjs --window "GitHub Copilot" --out <takes dir> --name <take> [--max 1500] [--profile <dir>]
//
// Files in <out>: <name>.rec.json (state starting | recording | stopped | ended | error; startedAt and stoppedAt in
// epoch ms; label "window:<HWND>:0"; settings with the native size; mime; file) and <name>.mp4 (H.264) when stopped.
// Stop: create <out>/<name>.stop (desktop_take.py stop), or after --max seconds, or when the window closes.
// Sync: recording t=0 = stoppedAt - file duration (verified on 01/12/2026 to +-0.2 s on a clock window; the
// MediaRecorder start event fires ~0.65 s after the first frame).
// The recorder page shows no preview and this script takes no screenshot: usable for an app the agent must not look
// at (GitHub Copilot app, references/hors-navigateur.md). Its window is minimized once the recording runs.
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.join(HERE, "package.json"));
const { chromium } = require("playwright");

const arg = (name, def) => { const i = process.argv.indexOf("--" + name); return i > 0 ? process.argv[i + 1] : def; };
const WINDOW = arg("window");
const OUT = arg("out");
const NAME = arg("name");
const MAX = Number(arg("max", "1500"));
const PROFILE = arg("profile", path.join(process.env.LOCALAPPDATA, "github-demo-studio", "profiles", "recorder"));
if (!WINDOW || !OUT || !NAME) {
    console.error('usage: node window_rec.mjs --window "<exact title>" --out <dir> --name <take> [--max seconds]');
    process.exit(2);
}
fs.mkdirSync(OUT, { recursive: true });
const statePath = path.join(OUT, NAME + ".rec.json");
const stopPath = path.join(OUT, NAME + ".stop");
if (fs.existsSync(stopPath)) fs.unlinkSync(stopPath);
const write = (o) => {
    const tmp = statePath + ".tmp";
    fs.writeFileSync(tmp, JSON.stringify({ window: WINDOW, ...o, updated: new Date().toISOString() }, null, 1));
    fs.renameSync(tmp, statePath);
};

write({ state: "starting" });
const ctx = await chromium.launchPersistentContext(PROFILE, {
    channel: "msedge", headless: false, viewport: { width: 900, height: 560 }, acceptDownloads: true,
    args: [`--auto-select-desktop-capture-source=${WINDOW}`, "--window-position=40,40", "--window-size=920,700",
        "--disable-features=Translate"],
});
let rec = {};
try {
    const page = ctx.pages()[0] || (await ctx.newPage());
    await page.goto(pathToFileURL(path.join(HERE, "window_rec.html")).href);
    await page.click("#start");
    await page.waitForFunction(() => ["recording", "error"].includes(window.REC.state), null, { timeout: 20000 });
    rec = await page.evaluate(() => window.REC);
    if (rec.state !== "recording") throw new Error("capture did not start: " + (rec.error || rec.state));
    try {
        const cdp = await ctx.newCDPSession(page);
        const { windowId } = await cdp.send("Browser.getWindowForTarget");
        await cdp.send("Browser.setWindowBounds", { windowId, bounds: { windowState: "minimized" } });
    } catch { /* the recording does not depend on this window being visible */ }
    await page.waitForTimeout(1600);
    rec = await page.evaluate(() => window.REC);
    write({ state: "recording", ...rec });
    console.log(`RECORDING ${WINDOW} ${rec.label}`);
    const t0 = Date.now();
    while (!fs.existsSync(stopPath) && Date.now() - t0 < MAX * 1000) {
        await page.waitForTimeout(200);
        const st = await page.evaluate(() => window.REC.state).catch(() => "gone");
        if (st !== "recording") break;
    }
    const why = fs.existsSync(stopPath) ? "stop file" : Date.now() - t0 >= MAX * 1000 ? "max duration" : "window closed";
    const download = page.waitForEvent("download", { timeout: 180000 });
    rec = await page.evaluate((w) => window.stopRec(w), why);
    const dl = await download;
    const file = path.join(OUT, NAME + (String(rec.mime).startsWith("video/mp4") ? ".mp4" : ".webm"));
    await dl.saveAs(file);
    write({ state: "stopped", ...rec, file });
    console.log(`STOPPED ${why} ${file}`);
} catch (e) {
    write({ state: "error", ...rec, error: String(e) });
    console.error(String(e));
    process.exitCode = 1;
} finally {
    await ctx.close().catch(() => {});
    if (fs.existsSync(stopPath)) fs.unlinkSync(stopPath);
}
