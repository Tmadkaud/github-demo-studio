// Loads Playwright for the capture scripts: from node_modules next to them (runtime copy made by
// tools/setup.ps1) or from the shared install (%LOCALAPPDATA%\github-demo-studio\capture, or
// $GITHUB_DEMO_ENGINE_HOME\capture), so that every checkout (worktree) runs its own scripts.
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const LOCAL = process.env.LOCALAPPDATA || path.join(process.env.USERPROFILE || ".", "AppData", "Local");
export const RUNTIME_CAPTURE = path.join(process.env.GITHUB_DEMO_ENGINE_HOME || path.join(LOCAL, "github-demo-studio"), "capture");
const base = fs.existsSync(path.join(HERE, "node_modules", "playwright")) ? HERE : RUNTIME_CAPTURE;
if (!fs.existsSync(path.join(base, "node_modules", "playwright"))) {
    throw new Error(`Playwright is not installed in ${RUNTIME_CAPTURE}: run tools/setup.ps1`);
}
export const { chromium } = createRequire(path.join(base, "package.json"))("playwright");
