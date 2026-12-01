// Headless check of the « Studio démos GitHub » canvas: off-browser (desktop app) environment, consent, kickoff prompt,
// env editor. Open the canvas first (open_canvas), then:
//   node dev/ui_test.mjs <canvas url> [out dir]
// Playwright comes from the shared install (tools/setup.ps1). Exit code 1 when a check fails.
import { mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "../skills/github-demo-video/capture/playwright.mjs";

const url = process.argv[2];
const out = process.argv[3] || join(tmpdir(), "github-demo-studio-ui-test");
if (!url) {
    console.error("usage: node dev/ui_test.mjs <canvas url> [out dir]");
    process.exit(2);
}
mkdirSync(out, { recursive: true });
const report = [];
const check = (name, ok, detail = "") => report.push(`${ok ? "OK  " : "FAIL"} ${name}${detail ? " : " + detail : ""}`);

const browser = await chromium.launch({ channel: "msedge", headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 1700 } });
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
const preview = async () => {
    await page.evaluate(() => (document.querySelector("#preview").textContent = ""));
    await page.click("#btnPreview");
    await page.waitForFunction(() => document.querySelector("#preview")?.textContent.length > 100);
    return page.textContent("#preview");
};
try {
    await page.goto(url.replace(/\?.*$/, "") + "?tab=new");
    await page.waitForSelector("#envPick .card");
    const appCard = page.locator("#envPick .card[data-env=copilot-app]");
    check("carte copilot-app présente", (await appCard.count()) === 1);
    const meta = await appCard.locator(".meta").first().textContent();
    check("méta app de bureau", meta.includes("app de bureau") && meta.includes("« GitHub Copilot »") && meta.includes("prise aveugle"), meta);
    check("copilot-app présélectionné", (await appCard.getAttribute("class")).includes("on"));
    check("bloc hors navigateur visible", await page.isVisible("#desktopBox"));
    check("case consentement décochée par défaut", !(await page.isChecked("#desktopConsent")));
    await page.fill("#title", "Test hors navigateur");
    await page.fill("#scenario", "Montrer les vues Pull requests et Issues de la GitHub Copilot app, en lecture seule.");
    let p = await preview();
    check("prompt : ligne d'environnement app", p.includes("copilot-app : GitHub Copilot app (ce PC) | app de bureau, fenêtre « GitHub Copilot », prise aveugle"));
    check("prompt : procédure hors navigateur", p.includes("references/hors-navigateur.md") && p.includes("desktop_take.py"));
    check("prompt : chemin du SKILL.md", /Skill : \S+SKILL\.md \(lis-le en entier/.test(p));
    check("prompt : pas d'autorisation", p.includes("n'a pas autorisé l'enregistrement automatique"));
    check("prompt : ne jamais observer l'app", p.includes("ne regarde pas ses enregistrements"));
    check("prompt : plus l'ancienne consigne", !p.includes("Snipping Tool"));
    await page.check("#desktopConsent");
    p = await preview();
    check("prompt : autorisation donnée", p.includes("Autorisation de Thierry pour cette production") && p.includes("« GitHub Copilot »"));
    await page.screenshot({ path: join(out, "ui_new_app.png"), fullPage: true });
    await appCard.click();
    check("bloc masqué sans l'app", !(await page.isVisible("#desktopBox")));
    p = await preview();
    check("prompt sans l'app", p.includes("l'environnement copilot-app n'est pas dans le brief") && !p.includes("Autorisation de Thierry"));

    await page.click("nav button[data-tab=envs]");
    await page.waitForSelector("#envList .card");
    const envCard = page.locator("#envList .card", { hasText: "GitHub Copilot app (ce PC)" });
    const envMeta = await envCard.locator(".meta").first().textContent();
    check("onglet Environnements : méta", envMeta.includes("app · app de bureau"), envMeta);
    await envCard.locator("[data-envedit]").click();
    check("formulaire : type app", (await page.inputValue("#e_kind")) === "app");
    check("formulaire : champs app visibles", await page.isVisible("#appFields"));
    check("formulaire : fenêtre", (await page.inputValue("#e_window")) === "GitHub Copilot");
    check("formulaire : aveugle", (await page.inputValue("#e_observe")) === "blind");
    await page.screenshot({ path: join(out, "ui_envs_app.png"), fullPage: true });
    await page.selectOption("#e_kind", "repository");
    check("formulaire : champs app masqués (repository)", !(await page.isVisible("#appFields")));
    await page.click("#btnEnvReset");
    check("reset : type repository", (await page.inputValue("#e_kind")) === "repository");

    await page.click("nav button[data-tab=runs]");
    const runs = await page.locator("#runs .card").count();
    check("onglet Productions affiché", true, `${runs} production(s)`);
    const run = page.locator("#runs .card", { hasText: "pilote hors navigateur" });
    if (await run.count()) {
        const pill = await run.locator(".pill").first();
        check("production pilote : statut affiché", true, `${await pill.textContent()} (${await pill.getAttribute("class")})`);
    }
    await page.screenshot({ path: join(out, "ui_runs.png"), fullPage: false });
} catch (e) {
    check("exécution", false, String(e));
} finally {
    check("aucune erreur JS", errors.length === 0, errors.join(" | "));
    await browser.close();
    writeFileSync(join(out, "report.txt"), report.join("\n"), "utf8");
    console.log(report.join("\n"));
    const failed = report.filter((l) => l.startsWith("FAIL")).length;
    console.log(failed ? `${failed} check(s) failed` : `OK (${report.length} checks; screenshots in ${out})`);
    process.exitCode = failed ? 1 : 0;
}
