// End-to-end test of the « Studio démos GitHub » canvas without the app. The real extension (extension.mjs, studio.mjs,
// ui.html) runs with a simulated SDK (dev/harness/sdk.mjs) and a simulated pronunciation tool (no Azure); data, open
// links and folders go to a temporary folder. Checked: the local server and its access rules, every agent action, then
// every tab and button of the page in headless Edge, with both launch routes (direct create_session, and through the
// agent of the canvas's conversation when the app refuses the direct call, as on 02/12/2026).
//   node dev/e2e_canvas.mjs [--headed] [--keep]
// Without Playwright (tools/setup.ps1), only the server and the actions are tested. Exit code 1 when a check fails.
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import * as nodeModule from "node:module";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ARGS = process.argv.slice(2);

if (!process.env.GDS_E2E_TMP) {
    // The test runs in a child process: its server and file watcher keep the temporary folder open until it exits.
    const tmp = mkdtempSync(join(tmpdir(), "gds-e2e-"));
    const r = spawnSync(process.execPath, [fileURLToPath(import.meta.url), ...ARGS], { stdio: "inherit", env: { ...process.env, GDS_E2E_TMP: tmp } });
    if (ARGS.includes("--keep")) console.log(`Données du test gardées : ${tmp}`);
    else rmSync(tmp, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    process.exit(r.status ?? 1);
}

const TMP = process.env.GDS_E2E_TMP;
const EXT_DIR = join(ROOT, ".github", "extensions", "github-demo-studio");
const OPEN_LOG = join(TMP, "open.log");
Object.assign(process.env, {
    COPILOT_HOME: join(TMP, "copilot"),
    GITHUB_DEMO_STUDIO_HOME: join(TMP, "data"),
    GITHUB_DEMO_STUDIO_OPEN_LOG: OPEN_LOG,
    GITHUB_DEMO_STUDIO_PRON_CHECK: join(ROOT, "dev", "harness", "fake_pron_check.py"),
    EXTENSION_PATH: join(EXT_DIR, "extension.mjs"),
});
const INSTALLED_SKILL = join(TMP, "copilot", "skills", "github-demo-video");
mkdirSync(INSTALLED_SKILL, { recursive: true });
writeFileSync(join(INSTALLED_SKILL, "SKILL.md"), "---\nname: github-demo-video\ndescription: test\n---\n");
writeFileSync(OPEN_LOG, "");

const SDK = "@microsoft/copilot-sdk/extension";
const MOCK = pathToFileURL(join(ROOT, "dev", "harness", "sdk.mjs")).href;
if (nodeModule.registerHooks) {
    nodeModule.registerHooks({ resolve: (specifier, context, next) => (specifier === SDK ? { url: MOCK, shortCircuit: true } : next(specifier, context)) });
} else {
    nodeModule.register(`data:text/javascript,${encodeURIComponent(`export async function resolve(s, c, next) {
        return s === ${JSON.stringify(SDK)} ? { url: ${JSON.stringify(MOCK)}, shortCircuit: true } : next(s, c); }`)}`);
}

const LINK = "ghapp://sessions/0f1e2d3c-4b5a-4968-8776-655443322110";
const LINK2 = "ghapp://sessions/a1b2c3d4-e5f6-4789-8abc-def012345678";
const BARE = "4903f833-e9e7-45a9-b1ae-9172329c4246";
const MISSING = "Tool 'create_session' does not exist.";
const H = (globalThis.__studioHarness = { route: "direct", calls: [], sent: [], handlers: new Set() });
H.makeSession = () => ({
    sessionId: "e2e-session",
    rpc: {
        tools: {
            execute: async (request) => {
                H.calls.push(request);
                return H.route === "direct"
                    ? { resultType: "success", textResultForLlm: `Created child chat. Link to it with ${LINK}.` }
                    : { resultType: "failure", error: MISSING, textResultForLlm: MISSING };
            },
        },
    },
    send: async (options) => (H.sent.push(options), `message-${H.sent.length}`),
    on: (handler) => (H.handlers.add(handler), () => H.handlers.delete(handler)),
    log: async () => {},
});
const agentDoes = (...events) => events.forEach((e) => [...H.handlers].forEach((h) => h(e)));

const report = [];
const check = (name, ok, detail = "") => report.push(`${ok ? "OK  " : "FAIL"} ${name}${detail && !ok ? " : " + detail : ""}`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(fn, ms = 8000) {
    const end = Date.now() + ms;
    let v;
    do {
        v = await fn();
        if (v) return v;
        await sleep(100);
    } while (Date.now() < end);
    return v;
}
const opened = () => readFileSync(OPEN_LOG, "utf8").split(/\r?\n/).filter(Boolean);

try {
    await import(pathToFileURL(join(EXT_DIR, "extension.mjs")).href);
    const studio = await import(pathToFileURL(join(EXT_DIR, "studio.mjs")).href);
    const canvas = H.options?.canvases?.definitions?.[0];
    check("canvas déclaré (canvas non installé dans ce COPILOT_HOME)", canvas?.id === "github-demo-studio");
    const action = (name, input = {}) => canvas.actions.find((a) => a.name === name).handler({ input, sessionId: "e2e-session", instanceId: "e2e", canvasId: canvas.id });
    const failure = async (promise) => { try { await promise; return null; } catch (e) { return e; } };

    // ---------- server and access rules ----------
    const { url: BASE } = await canvas.open({ instanceId: "e2e", input: {} });
    const TOKEN = (await (await fetch(BASE)).text()).match(/const TOKEN = "([0-9a-f]+)"/)?.[1];
    check("page servie avec un jeton", !!TOKEN && BASE.startsWith("http://127.0.0.1:"));
    const api = async (path, body) => {
        const r = await fetch(new URL(path, BASE), body === undefined ? { headers: { "x-studio-token": TOKEN } }
            : { method: "POST", headers: { "x-studio-token": TOKEN, "content-type": "application/json" }, body: JSON.stringify(body) });
        return { status: r.status, body: await r.json().catch(() => ({})) };
    };
    check("API sans jeton : 403", (await fetch(new URL("/api/state", BASE))).status === 403);
    check("SSE sans jeton : 403", (await fetch(new URL("/events", BASE))).status === 403);
    check("audio : nom invalide refusé", (await fetch(new URL(`/audio/..%2F..%2Fx.wav?t=${TOKEN}`, BASE))).status === 400);
    let r = await api("/api/state");
    check("état initial : environnements livrés, aucune production", r.status === 200 && r.body.environments.length >= 1 && r.body.runs.length === 0);
    const ENV_COUNT = r.body.environments.length;
    check("état : phases où une production peut être retirée", Array.isArray(r.body.archivable) && r.body.archivable.includes("bloqué"));
    check("ouvrir : lien hors GitHub refusé", (await api("/api/open", { url: "https://example.com/" })).status === 400);
    check("ouvrir : lien d'app invalide refusé", (await api("/api/open", { url: "ghapp://sessions/pas-un-id" })).status === 400);
    check("ouvrir : dossier hors des données refusé", (await api("/api/open", { path: process.env.SystemRoot || "C:\\Windows" })).status === 404);
    check("production : identifiant refusé", (await api("/api/run?id=" + encodeURIComponent("..\\..\\copilot"))).status === 400);
    check("aucun lien ouvert par ces refus", opened().length === 0);

    // ---------- agent actions ----------
    const state = await action("get_state");
    check("action get_state", state.environments.length === ENV_COUNT && Array.isArray(state.runs) && state.langs.en === "English");
    const env = await action("upsert_environment", { env: { id: "e2e-org", label: "Org e2e", kind: "organization", host: "github.com",
        url: "https://github.com/e2e-org", content: "Vide", permissions: "Lecture seule" } });
    check("action upsert_environment", env.id === "e2e-org" && env.edge_profile === "e2e-org" && env.default === false);
    check("action upsert_environment : identifiant invalide refusé", (await failure(action("upsert_environment", { env: { id: "Pas Valide", label: "x" } })))?.code === "bad_env_id");
    const term = await action("add_term", { term: "E2E Gizmo", cat: "product", say_fr: "I deux I guizmo" });
    check("action add_term", term.t === "E2E Gizmo" && term.say_fr === "I deux I guizmo");
    const brief = { title: "E2E action", scenario: "Brief créé par une action d'agent pendant le test.", languages: ["en"], duration_tier: "1", environments: ["bassoon"] };
    check("action create_brief : brief invalide refusé", (await failure(action("create_brief", { brief: { ...brief, scenario: "court" } })))?.code === "bad_brief");
    const created = await action("create_brief", { brief });
    check("action create_brief", /^\d{4}-\d{2}-\d{2}-e2e-action$/.test(created.id) && created.status.phase === "brief", JSON.stringify(created).slice(0, 200));
    let st = await action("launch_run", { run_id: created.id, mode: "plan" });
    check("action launch_run (route directe)", st.route === "direct" && st.session === LINK && H.calls.at(-1)?.name === "create_session"
        && H.calls.at(-1)?.arguments?.kickoff?.mode === "plan" && H.sent.length === 0, JSON.stringify(st).slice(0, 200));
    check("lancement : la skill installée dans le kickoff", H.calls.at(-1)?.arguments?.kickoff?.prompt.includes(join(INSTALLED_SKILL, "SKILL.md")));
    st = await action("update_run_status", { run_id: created.id, phase: "montage", message: "Montage e2e", progress: 0.5 });
    check("action update_run_status", st.phase === "montage" && st.progress === 0.5 && st.log.at(-1).message === "Montage e2e");
    check("action archive_run : refusée pendant la production", (await failure(action("archive_run", { run_id: created.id })))?.code === "run_active");
    check("action focus sans canvas affiché", (await action("focus", { tab: "runs" })).listeners === 0);

    // ---------- page ----------
    let chromium = null;
    try {
        ({ chromium } = await import(pathToFileURL(join(ROOT, "skills", "github-demo-video", "capture", "playwright.mjs")).href));
    } catch (e) {
        report.push(`SKIP interface : ${String(e?.message || e).split("\n")[0]}`);
    }
    if (chromium) {
        const browser = await chromium.launch({ channel: "msedge", headless: !ARGS.includes("--headed") });
        const page = await browser.newPage({ viewport: { width: 1280, height: 1600 } });
        const errors = [];
        page.on("pageerror", (e) => errors.push(String(e)));
        // Refused requests (400, 403, 404) are expected in the error cases and checked one by one.
        page.on("console", (m) => m.type() === "error" && !m.text().startsWith("Failed to load resource") && errors.push(m.text()));
        // The clipboard of the test never reaches the system clipboard.
        await page.addInitScript(() => {
            window.__copied = [];
            Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: (t) => (window.__copied.push(t), Promise.resolve()) } });
        });
        const bannerText = async () => (await page.textContent("#banner")) || "";
        const waitBanner = async (re) => page.waitForFunction((src) => new RegExp(src).test(document.querySelector("#banner").textContent), re.source, { timeout: 8000 })
            .then(() => true, () => false);
        const tab = (name) => page.click(`nav button[data-tab=${name}]`);
        try {
            await page.goto(BASE);
            await page.waitForSelector("#envPick .card");

            // Nouvelle démo
            check("Nouvelle démo : onglet affiché", await page.isVisible("#tab-new") && !(await page.isVisible("#tab-runs")));
            const preselected = state.environments.filter((e) => e.default).length;
            check("environnements : présélection", (await page.locator("#envPick .card.on").count()) === preselected && (await page.locator("#envPick .card").count()) === ENV_COUNT + 1);
            await page.fill("#title", "E2E interface");
            await page.fill("#scenario", "Montrer le canvas de bout en bout, sans l'app, avec des données de test.");
            await page.fill("#audience", "Équipe du Studio");
            await page.fill("#notes", "Données fictives.");
            await page.click('#langs input[data-lang="es"]');
            await page.click('#langs input[data-lang="pt"]');
            await page.click('#langs input[data-lang="fr"]');
            check("langues : en, es, pt et leurs voix", (await page.locator("#voices select[data-voice]").count()) === 3 && (await page.locator("#voices select[data-ptloc]").count()) === 1);
            await page.selectOption("#voices select[data-ptloc]", "pt-PT");
            await page.click('#voiceover button[data-v="without"]');
            check("sans voice-over : voix masquées", !(await page.isVisible("#voices")));
            await page.click('#voiceover button[data-v="both"]');
            check("les deux versions : voix affichées", await page.isVisible("#voices"));
            await page.click('#slides button[data-v="false"]');
            check("sans slides : aide adaptée", (await page.textContent("#slidesHelp")).includes("Uniquement des séquences filmées"));
            await page.click('#tiers button[data-v="5"]');
            check("palier 5 min choisi", (await page.getAttribute('#tiers button[data-v="5"]', "class")).includes("on"));
            for (const e of state.environments) {
                const on = (await page.getAttribute(`#envPick .card[data-env="${e.id}"]`, "class")).includes("on");
                if (on !== (e.id === "bassoon" || e.id === "copilot-app")) await page.click(`#envPick .card[data-env="${e.id}"]`);
            }
            check("environnements : bassoon et copilot-app choisis", (await page.locator("#envPick .card.on").count()) === 2);
            check("app de bureau : bloc d'autorisation visible", await page.isVisible("#desktopBox"));
            await page.check("#desktopConsent");
            check("où travailler : repository de bassoon proposé", (await page.locator('#where option[value="bassoon"]').count()) === 1);
            await page.selectOption("#where", "bassoon");
            await page.selectOption("#model", "claude-sonnet-5.5");
            await page.selectOption("#mode", "interactive");
            await page.click("#btnPreview");
            await page.waitForFunction(() => document.querySelector("#preview").textContent.length > 200);
            const prompt = await page.textContent("#preview");
            check("aperçu du prompt : brief complet", ["E2E interface", "Équipe du Studio", "en (", "es (", "pt-PT", "sans slides", "Les deux", "5 min", "copilot-app :",
                "window_rec", "Données fictives."].every((x) => prompt.includes(x)), prompt.slice(0, 400));
            await page.click("#btnCopy");
            check("copier : prompt copié", await waitBanner(/Prompt copié/) && (await page.evaluate(() => window.__copied.at(-1))) === prompt, await bannerText());
            await page.evaluate(() => {
                navigator.clipboard.writeText = () => Promise.reject(new Error("refusé"));
                document.execCommand = () => false;
            });
            await page.click("#btnCopy");
            check("copier refusé par l'app : prompt sélectionné pour Ctrl+C", await waitBanner(/Ctrl\+C/) && (await page.evaluate(() => getSelection().toString())).includes("E2E interface"),
                await bannerText());
            await page.click("#btnSave");
            check("enregistrer le brief", await waitBanner(/Brief enregistré/), await bannerText());
            const savedId = (await bannerText()).match(/Brief enregistré : (\S+)/)?.[1];
            check("Productions : compteur à jour (SSE)", await until(async () => (await page.textContent("#runCount")) === "2"));

            // launch: the app refuses the direct call, the agent of the conversation creates the session
            H.route = "missing";
            const sentBefore = H.sent.length;
            await page.click("#btnLaunch");
            check("lancer (appel direct refusé) : demande confiée à l'agent", await waitBanner(/Production demandée/), await bannerText());
            check("lancer : onglet Productions affiché", await until(() => page.isVisible("#tab-runs")));
            const request = H.sent[sentBefore];
            check("lancer : message court à l'agent", !!request && request.displayPrompt.startsWith(studio.CANVAS_NAME) && request.prompt.includes("create_session"));
            const reqArgs = request ? JSON.parse(request.prompt.slice(request.prompt.indexOf("{"), request.prompt.lastIndexOf("}") + 1)) : {};
            check("lancer : choix du formulaire transmis", reqArgs.session_kind === "project" && reqArgs.workspace_type === "worktree" && reqArgs.kickoff?.model === "claude-sonnet-5.5"
                && reqArgs.kickoff?.mode === "interactive" && reqArgs.name?.startsWith("Démo vidéo : E2E interface"), JSON.stringify(reqArgs).slice(0, 300));
            agentDoes({ type: "tool.execution_start", data: { toolCallId: "t1", toolName: "create_session", arguments: reqArgs } },
                { type: "tool.execution_complete", data: { toolCallId: "t1", success: true, result: { content: `Created child chat. Link to it with ${LINK2}.` } } });
            const card = page.locator("#runs .card", { hasText: "E2E interface" });
            const linkOf = async (c) => (await c.locator("button[data-url]").count()) ? c.locator("button[data-url]").getAttribute("data-url") : null;
            check("lancer : lien de la session créée par l'agent affiché", (await until(() => linkOf(card))) === LINK2);
            await card.locator("button[data-url]").click();
            check("Ouvrir la session", await until(() => opened().includes(LINK2)));
            await card.locator("button", { hasText: "Dossier du projet" }).click();
            check("Dossier du projet", await until(() => opened().some((l) => l === join(TMP, "data", "runs", savedId))), opened().join(" | "));

            // resume the brief: same production
            await card.locator("[data-edit]").click();
            check("Reprendre le brief : formulaire rempli", await until(async () => (await page.inputValue("#title")) === "E2E interface" && await page.isVisible("#tab-new")));
            check("Reprendre le brief : choix conservés", await page.isChecked('#langs input[data-lang="pt"]') && !(await page.isChecked('#langs input[data-lang="fr"]'))
                && await page.isChecked("#desktopConsent") && (await page.getAttribute('#voiceover button[data-v="both"]', "class")).includes("on"));
            await page.fill("#notes", "Données fictives, brief repris.");
            await page.click("#btnSave");
            check("Reprendre le brief : même production mise à jour", await waitBanner(new RegExp(`Brief enregistré : ${savedId}\\b`))
                && (await studio.getRun(savedId)).brief.notes === "Données fictives, brief repris.", await bannerText());

            // relaunch: two clicks, same choices as the launch
            await tab("runs");
            await sleep(800);
            H.route = "direct";
            const callsBefore = H.calls.length;
            const relaunch = card.locator("[data-relaunch]");
            await relaunch.click();
            check("Relancer : le premier clic demande confirmation", (await relaunch.textContent()).includes("Confirmer") && H.calls.length === callsBefore);
            await studio.updateStatus(created.id, { message: "Mise à jour pendant la confirmation" });
            await sleep(900);
            await relaunch.click();
            check("Relancer : le deuxième clic crée la session (malgré une mise à jour de la liste)", await waitBanner(/relancée/) && H.calls.length === callsBefore + 1, await bannerText());
            const last = H.calls.at(-1)?.arguments || {};
            check("Relancer : mêmes choix qu'au lancement", last.session_kind === "project" && last.kickoff?.mode === "interactive" && last.kickoff?.model === "claude-sonnet-5.5");
            check("Relancer : nouveau lien affiché", (await until(async () => (await linkOf(card)) === LINK)) === true);

            // archive: a brief never launched leaves the list, the folder stays in archive/
            const draft = await action("create_brief", { brief: { ...brief, title: "E2E à retirer" } });
            const draftCard = page.locator("#runs .card", { hasText: "E2E à retirer" });
            await draftCard.waitFor({ timeout: 8000 });
            const archive = draftCard.locator("[data-archive]");
            await archive.click();
            check("Retirer de la liste : le premier clic demande confirmation", (await archive.textContent()).includes("Confirmer") && existsSync(join(TMP, "data", "runs", draft.id)));
            await archive.click();
            check("Retirer de la liste : production retirée", await waitBanner(/retirée de la liste/) && await until(async () => (await draftCard.count()) === 0), await bannerText());
            check("Retirer de la liste : dossier gardé dans archive", existsSync(join(TMP, "data", "archive", draft.id, "brief.json")));
            const busyCard = page.locator("#runs .card", { hasText: "E2E action" });
            check("production en cours : pas de « Retirer de la liste »", (await busyCard.locator("[data-archive]").count()) === 0);
            await busyCard.locator("[data-relaunch]").click();
            check("production en cours : la relance prévient", (await busyCard.locator("[data-relaunch]").textContent()).includes("une session y travaille peut-être"));

            // id written by tools/status.py --session <id>
            await studio.updateStatus(created.id, { session: BARE });
            check("id nu de status.py : lien affiché", (await until(async () => (await linkOf(busyCard)) === `ghapp://sessions/${BARE}`)) === true);
            await busyCard.locator("button[data-url]").click();
            check("id nu de status.py : la session s'ouvre", await until(() => opened().includes(`ghapp://sessions/${BARE}`)));

            // Environnements
            await tab("envs");
            await page.waitForSelector("#envList .card");
            check("Environnements : fiches listées", (await page.locator("#envList .card").count()) === ENV_COUNT + 1);
            const link = page.locator("#envList a.lnk[data-url]").first();
            const target = await link.getAttribute("data-url");
            await link.click();
            check("Environnements : lien ouvert", await until(() => opened().includes(target)), target);
            await page.locator("#envList .card", { hasText: "Org e2e" }).locator("[data-envedit]").click();
            check("Modifier : formulaire rempli", (await page.inputValue("#e_id")) === "e2e-org" && (await page.inputValue("#e_kind")) === "organization"
                && (await page.textContent("#envFormTitle")).includes("Org e2e"));
            await page.fill("#e_label", "Org e2e modifiée");
            await page.click("#btnEnvSave");
            check("Modifier : fiche enregistrée", await waitBanner(/Org e2e modifiée/) && await until(async () => (await page.locator("#envList .card", { hasText: "Org e2e modifiée" }).count()) === 1),
                await bannerText());
            await page.selectOption("#e_kind", "app");
            check("type app de bureau : champs de l'app affichés", await page.isVisible("#appFields"));
            await page.click("#btnEnvReset");
            check("Vider le formulaire", (await page.inputValue("#e_id")) === "" && (await page.inputValue("#e_kind")) === "repository" && !(await page.isVisible("#appFields")));
            await page.fill("#e_id", "Pas Valide");
            await page.fill("#e_label", "x");
            await page.click("#btnEnvSave");
            check("identifiant invalide : erreur affichée", await waitBanner(/Identifiant/), await bannerText());
            await page.click("#btnEnvReset");
            await page.fill("#e_id", "e2e-app");
            await page.fill("#e_label", "App e2e");
            await page.selectOption("#e_kind", "app");
            await page.fill("#e_window", "Bloc-notes");
            await page.uncheck("#e_default");
            await page.click("#btnEnvSave");
            check("nouvelle app de bureau enregistrée", await waitBanner(/App e2e/) && await until(async () => (await page.locator('#envPick .card[data-env="e2e-app"]').count()) === 1),
                await bannerText());
            const del = page.locator("#envList .card", { hasText: "Org e2e modifiée" }).locator("[data-envdel]");
            await del.click();
            check("Supprimer : le premier clic demande confirmation", (await del.textContent()).includes("Confirmer"));
            await del.click();
            check("Supprimer : fiche retirée", await waitBanner(/Environnement retiré/) && await until(async () => (await page.locator("#envList .card", { hasText: "Org e2e modifiée" }).count()) === 0),
                await bannerText());

            // Lexique
            await tab("lex");
            await page.waitForFunction(() => Number(document.querySelector("#lexCount").textContent) > 0);
            const total = Number(await page.textContent("#lexCount"));
            check("Lexique : termes chargés", total > 50, String(total));
            check("Lexique : terme ajouté par l'action add_term", (await page.locator("#lexBody tr", { hasText: "E2E Gizmo" }).count()) === 1);
            await page.fill("#lexSearch", "Gizmo");
            check("Lexique : filtre", (await page.textContent("#lexCount")) === "1");
            await page.fill("#lexSearch", "");
            await page.fill("#t_term", "E2E Widget");
            await page.fill("#t_say_fr", "I deux I ouidjette");
            await page.click("#btnTerm");
            check("Lexique : terme ajouté", await waitBanner(/E2E Widget/) && await until(async () => (await page.locator("#lexBody tr", { hasText: "E2E Widget" }).count()) === 1),
                await bannerText());
            await page.locator("#lexBody tr", { hasText: "E2E Widget" }).locator("[data-delterm]").click();
            check("Lexique : terme retiré", await waitBanner(/Terme retiré/) && await until(async () => (await page.locator("#lexBody tr", { hasText: "E2E Widget" }).count()) === 0),
                await bannerText());
            await page.fill("#p_term", "GitHub");
            await page.selectOption("#p_lang", "fr");
            await page.fill("#p_say", "Guite-heub");
            await page.click("#btnPron");
            await page.waitForSelector("#pronOut audio", { timeout: 20000 }).catch(() => {});
            check("Tester la prononciation : trois lectures", (await page.locator("#pronOut audio").count()) === 3, await bannerText());
            if (await page.locator("#pronOut audio").count()) {
                const audio = await page.evaluate(async (src) => {
                    const res = await fetch(src);
                    return { status: res.status, type: res.headers.get("content-type"), size: (await res.arrayBuffer()).byteLength };
                }, await page.getAttribute("#pronOut audio", "src"));
                check("Tester la prononciation : audio servi", audio.status === 200 && audio.type === "audio/wav" && audio.size > 44, JSON.stringify(audio));
                await page.click('#pronOut [data-keep="say"]');
                check("Tester la prononciation : lecture gardée", await waitBanner(/Guite-heub/), await bannerText());
                await page.fill("#lexSearch", "Guite-heub");
                const row = page.locator("#lexBody tr").filter({ has: page.locator("td:first-child b", { hasText: /^GitHub$/ }) });
                check("Lexique : lecture fr enregistrée (perso)", await until(async () => (await row.count()) === 1 && (await row.textContent()).includes("Guite-heub")
                    && (await row.textContent()).includes("perso")));
            }

            // agent actions that drive the page (SSE)
            const focus = await action("focus", { tab: "envs" });
            check("action focus : onglet affiché", focus.listeners >= 1 && await until(() => page.isVisible("#tab-envs")));
            const prefill = await action("prefill_form", { brief: { title: "Prérempli par l'agent", scenario: "Scénario prérempli par une action d'agent.",
                languages: ["fr"], environments: ["bassoon"], duration_tier: "1", voiceover: "without" } });
            check("action prefill_form : formulaire prérempli", prefill.listeners >= 1 && await until(async () => (await page.inputValue("#title")) === "Prérempli par l'agent")
                && await page.isVisible("#tab-new") && !(await page.isVisible("#voices")) && (await page.locator("#envPick .card.on").count()) === 1);
        } catch (e) {
            check("interface", false, String(e?.stack || e).split("\n").slice(0, 3).join(" "));
        } finally {
            check("aucune erreur JavaScript dans la page", errors.length === 0, errors.join(" | "));
            await browser.close();
        }
    }
    const archived = await failure(action("archive_run", { run_id: created.id }));
    check("action archive_run : production en cours toujours refusée", archived?.code === "run_active");
} catch (e) {
    check("exécution", false, String(e?.stack || e));
}
console.log(report.join("\n"));
const failed = report.filter((l) => l.startsWith("FAIL")).length;
const skipped = report.some((l) => l.startsWith("SKIP"));
console.log(failed ? `${failed} check(s) failed` : `OK (${report.filter((l) => l.startsWith("OK")).length} checks${skipped ? ", interface non testée" : ""})`);
process.exit(failed ? 1 : 0);
