// End-to-end test of the « Studio démos GitHub » canvas without the app. The real extension (extension.mjs, studio.mjs,
// ui.html) runs with simulated stand-ins (dev/harness/): the SDK (sdk.mjs), gh (fake_gh.mjs, two GitHub accounts of the
// app), the Edge sign-in script (fake_login.mjs), the pronunciation tool (fake_pron_check.py) and Azure Speech (a local
// server). Data, Edge profiles, open links and folders go to a temporary folder; nothing goes to GitHub or Azure.
// Checked: the local server and its access rules, every agent action, then every tab and button of the page in headless
// Edge: settings and prerequisites, environments (access check with the app's accounts, filming profile), the brief and
// its prompt, both launch routes (direct create_session, and through the agent of the canvas's conversation when the app
// refuses the direct call, as on 02/12/2026), productions, lexicon.
//   node dev/e2e_canvas.mjs [--headed] [--keep]   (--keep: data and screenshots kept, in <temp>\gds-e2e-*\shots)
// Without Playwright (tools/setup.ps1), only the server and the actions are tested. Exit code 1 when a check fails.
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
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
// Playwright first: it finds its runtime from GITHUB_DEMO_ENGINE_HOME, which then points to the test folder.
let chromium = null;
let noPlaywright = "";
try {
    ({ chromium } = await import(pathToFileURL(join(ROOT, "skills", "github-demo-video", "capture", "playwright.mjs")).href));
} catch (e) {
    noPlaywright = String(e?.message || e).split("\n")[0];
}

const EXT_DIR = join(ROOT, ".github", "extensions", "github-demo-studio");
const HARNESS = join(ROOT, "dev", "harness");
const OPEN_LOG = join(TMP, "open.log");
const DELIVERY = join(TMP, "livraison");
// The accounts of this PC never reach the test: two test accounts of the app instead (names and tokens of fake_gh.mjs).
for (const k of Object.keys(process.env)) {
    if (["GH_TOKEN", "GH_HOST", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "AZURE_SPEECH_ENDPOINT"].includes(k) || k.startsWith("COPILOT_GH_ACCOUNT_")) {
        delete process.env[k];
    }
}
Object.assign(process.env, {
    COPILOT_HOME: join(TMP, "copilot"),
    GITHUB_DEMO_STUDIO_HOME: join(TMP, "data"),
    GITHUB_DEMO_ENGINE_HOME: join(TMP, "engine"),
    GITHUB_DEMO_STUDIO_OPEN_LOG: OPEN_LOG,
    GITHUB_DEMO_STUDIO_PRON_CHECK: join(HARNESS, "fake_pron_check.py"),
    GITHUB_DEMO_STUDIO_GH: join(HARNESS, "fake_gh.mjs"),
    GITHUB_DEMO_STUDIO_LOGIN_SCRIPT: join(HARNESS, "fake_login.mjs"),
    GITHUB_DEMO_STUDIO_SPEECH_TOKEN: "e2e-speech-token",
    GH_TOKEN: "tok-default",
    COPILOT_GH_ACCOUNT_github_2E_com_e2e_2D_user: "tok-default",
    COPILOT_GH_ACCOUNT_e2e_2D_tenant_2E_ghe_2E_com_molly_5F_e2e: "tok-molly",
    EXTENSION_PATH: join(EXT_DIR, "extension.mjs"),
});
const INSTALLED_SKILL = join(TMP, "copilot", "skills", "github-demo-video");
mkdirSync(INSTALLED_SKILL, { recursive: true });
writeFileSync(join(INSTALLED_SKILL, "SKILL.md"), "---\nname: github-demo-video\ndescription: test\n---\n");
writeFileSync(OPEN_LOG, "");

const SDK = "@microsoft/copilot-sdk/extension";
const MOCK = pathToFileURL(join(HARNESS, "sdk.mjs")).href;
if (nodeModule.registerHooks) {
    nodeModule.registerHooks({ resolve: (specifier, context, next) => (specifier === SDK ? { url: MOCK, shortCircuit: true } : next(specifier, context)) });
} else {
    nodeModule.register(`data:text/javascript,${encodeURIComponent(`export async function resolve(s, c, next) {
        return s === ${JSON.stringify(SDK)} ? { url: ${JSON.stringify(MOCK)}, shortCircuit: true } : next(s, c); }`)}`);
}

// Azure Speech stand-in: a short WAV for the test token.
let speechCalls = 0;
const speech = createServer((req, res) => {
    speechCalls++;
    if (req.method !== "POST" || req.url !== "/tts/cognitiveservices/v1" || req.headers.authorization !== "Bearer e2e-speech-token") {
        res.writeHead(401);
        return res.end();
    }
    const data = Buffer.alloc(3200);
    const head = Buffer.alloc(44);
    head.write("RIFF", 0); head.writeUInt32LE(36 + data.length, 4); head.write("WAVEfmt ", 8); head.writeUInt32LE(16, 16); head.writeUInt16LE(1, 20);
    head.writeUInt16LE(1, 22); head.writeUInt32LE(16000, 24); head.writeUInt32LE(32000, 28); head.writeUInt16LE(2, 32); head.writeUInt16LE(16, 34);
    head.write("data", 36); head.writeUInt32LE(data.length, 40);
    res.writeHead(200, { "Content-Type": "audio/wav" });
    res.end(Buffer.concat([head, data]));
});
await new Promise((r) => speech.listen(0, "127.0.0.1", r));
const SPEECH_URL = `http://127.0.0.1:${speech.address().port}`;

const LINK = "ghapp://sessions/0f1e2d3c-4b5a-4968-8776-655443322110";
const LINK2 = "ghapp://sessions/a1b2c3d4-e5f6-4789-8abc-def012345678";
const BARE = "4903f833-e9e7-45a9-b1ae-9172329c4246";
const MISSING = "Tool 'create_session' does not exist.";
const PROJECT = "11111111-2222-4333-8444-555555555555";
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
    // A repository of the user, with its repository in the app (« Où travailler »).
    await studio.saveEnvironment({ id: "demo-repo", label: "Demo repo (e2e)", kind: "repository", host: "github.com", url: "https://github.com/e2e-org/demo-repo",
        account: "e2e-user", access: "admin", app_project_id: PROJECT, content: "Données fictives", default: true });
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
    check("état initial : l'app de bureau livrée et le repository du test, aucune production",
        r.status === 200 && r.body.environments.map((e) => e.id).sort().join(",") === "copilot-app,demo-repo" && r.body.runs.length === 0, JSON.stringify(r.body.environments?.map((e) => e.id)));
    const ENV_COUNT = r.body.environments.length;
    check("état : comptes de l'app, sans leurs jetons", r.body.accounts.map((a) => `${a.login}@${a.host}${a.default ? "*" : ""}`).join(",") === "e2e-user@github.com*,molly_e2e@e2e-tenant.ghe.com"
        && !JSON.stringify(r.body).includes("tok-"), JSON.stringify(r.body.accounts));
    check("état : réglages vides, pas de voix", r.body.settings.name === "" && r.body.speech_endpoint === "" && r.body.access.length === 4);
    check("état : phases où une production peut être retirée", Array.isArray(r.body.archivable) && r.body.archivable.includes("bloqué"));
    check("ouvrir : lien hors GitHub refusé", (await api("/api/open", { url: "https://example.com/" })).status === 400);
    check("ouvrir : lien d'app invalide refusé", (await api("/api/open", { url: "ghapp://sessions/pas-un-id" })).status === 400);
    check("ouvrir : dossier hors des données refusé", (await api("/api/open", { path: process.env.SystemRoot || "C:\\Windows" })).status === 404);
    check("production : identifiant refusé", (await api("/api/run?id=" + encodeURIComponent("..\\..\\copilot"))).status === 400);
    check("aucun lien ouvert par ces refus", opened().length === 0);

    // ---------- agent actions ----------
    const state = await action("get_state");
    check("action get_state", state.environments.length === ENV_COUNT && Array.isArray(state.runs) && state.langs.en === "English" && state.accounts.length === 2);
    const env = await action("upsert_environment", { env: { id: "e2e-org", label: "Org e2e", kind: "organization", host: "github.com",
        url: "https://github.com/e2e-org", content: "Vide", permissions: "Lecture seule" } });
    check("action upsert_environment", env.id === "e2e-org" && env.edge_profile === "e2e-org" && env.default === false);
    check("action upsert_environment : identifiant invalide refusé", (await failure(action("upsert_environment", { env: { id: "Pas Valide", label: "x" } })))?.code === "bad_env_id");
    await action("upsert_environment", { env: { id: "ghe-ent", label: "Enterprise e2e (GHE.com)", kind: "enterprise", host: "e2e-tenant.ghe.com",
        url: "https://e2e-tenant.ghe.com/enterprises/e2e-ent", account: "molly_e2e", access: "admin", can_create: true } });
    await action("upsert_environment", { env: { id: "nobody-env", label: "Org inconnue", kind: "organization", host: "e2e-tenant.ghe.com",
        url: "https://e2e-tenant.ghe.com/e2e-org", account: "nobody" } });
    const partial = await action("upsert_environment", { env: { id: "ghe-ent", content: "Vide : partir de zéro" } });
    check("action upsert_environment : modification partielle", partial.account === "molly_e2e" && partial.access === "admin" && partial.can_create === true
        && partial.content === "Vide : partir de zéro", JSON.stringify(partial));
    const ent = await action("check_environment", { id: "ghe-ent" });
    check("action check_environment : GHE.com avec le compte de l'app", ent.ok && ent.login === "molly_e2e" && ent.via === "compte molly_e2e de l'app"
        && ent.level_label === "Owner" && !ent.warning, JSON.stringify(ent));
    await action("upsert_environment", { env: { id: "ghe-scope", label: "Enterprise sans read:enterprise", kind: "enterprise", host: "e2e-tenant.ghe.com",
        url: "https://e2e-tenant.ghe.com/enterprises/e2e-scope", account: "molly_e2e", access: "contribute" } });
    const scope = await action("check_environment", { id: "ghe-scope" });
    check("action check_environment : rôle d'enterprise non lisible, compte vérifié", scope.ok && scope.login === "molly_e2e" && !scope.level
        && scope.warning.includes("read:enterprise") && scope.warning.includes("demo-org, demo-org-2"), JSON.stringify(scope));
    await studio.deleteEnvironment("ghe-scope");
    check("action check_environment : app de bureau refusée", (await failure(action("check_environment", { id: "copilot-app" })))?.code === "not_github");
    check("action save_settings : endpoint invalide refusé", (await failure(action("save_settings", { speech_endpoint: "https://example.com" })))?.code === "bad_settings");
    const term = await action("add_term", { term: "E2E Gizmo", cat: "product", say_fr: "I deux I guizmo" });
    check("action add_term", term.t === "E2E Gizmo" && term.say_fr === "I deux I guizmo");
    const brief = { title: "E2E action", scenario: "Brief créé par une action d'agent pendant le test.", languages: ["en"], duration_tier: "1", environments: ["demo-repo"] };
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
    if (!chromium) {
        report.push(`SKIP interface : ${noPlaywright}`);
    } else {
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
        const waitBanner = async (re, timeout = 8000) => page.waitForFunction((src) => new RegExp(src).test(document.querySelector("#banner").textContent), re.source, { timeout })
            .then(() => true, () => false);
        const tab = (name) => page.click(`nav button[data-tab=${name}]`);
        const shot = (name) => page.screenshot({ path: join(TMP, "shots", `${name}.png`), fullPage: true });
        mkdirSync(join(TMP, "shots"), { recursive: true });
        const envCard = (label) => page.locator("#envList .card", { hasText: label });
        try {
            await page.goto(BASE);
            await page.waitForSelector("#envPick .card");

            // Nouvelle démo, before any setting: no Azure Speech endpoint
            check("Nouvelle démo : onglet affiché", await page.isVisible("#tab-new") && !(await page.isVisible("#tab-runs")));
            check("sans endpoint Azure Speech : avertissement sur le voice-over", await page.isVisible("#voiceWarn"));
            await page.click('#voiceover button[data-v="without"]');
            check("sans voice-over : pas d'avertissement", !(await page.isVisible("#voiceWarn")));
            await page.click('#voiceover button[data-v="with"]');

            // Réglages
            await tab("settings");
            check("Réglages : onglet affiché", await page.isVisible("#tab-settings"));
            check("Réglages : comptes de l'app", (await page.locator("#accounts li").count()) === 2 && (await page.textContent("#accounts")).includes("par défaut"));
            await page.waitForSelector('#doctor li[data-check="speech"]', { timeout: 60000 }).catch(() => {});
            const doctor = await page.$$eval("#doctor li", (ls) => ls.map((l) => `${l.dataset.check}:${l.querySelector(".pill").textContent}`));
            check("Réglages : prérequis de ce PC", ["node", "python", "git", "gh", "edge", "playwright", "remotion", "skill", "accounts", "az", "speech"]
                .every((x) => doctor.some((d) => d.startsWith(x + ":"))) && doctor.includes("gh:OK") && doctor.includes("accounts:OK") && doctor.includes("speech:à faire"),
                doctor.join(" "));
            await page.fill("#s_speech", "http://example.com");
            await page.click("#btnSettingsSave");
            check("Réglages : endpoint invalide refusé", await waitBanner(/Endpoint Azure Speech attendu/), await bannerText());
            await page.fill("#s_name", "Camille");
            await page.selectOption("#s_lang", "en");
            await page.fill("#s_delivery", DELIVERY);
            await page.fill("#s_speech", "https://e2e-speech.cognitiveservices.azure.com/");
            await page.click("#btnSettingsSave");
            const saved = await waitBanner(/Réglages enregistrés/) && JSON.parse(readFileSync(join(TMP, "data", "settings.json"), "utf8"));
            check("Réglages : enregistrés", saved && saved.name === "Camille" && saved.report_language === "en" && saved.delivery_dir === DELIVERY
                && saved.speech_endpoint === "https://e2e-speech.cognitiveservices.azure.com", JSON.stringify(saved));
            check("Réglages : dossier de livraison affiché", (await page.textContent("#s_deliveryHelp")).includes(DELIVERY));
            process.env.AZURE_SPEECH_ENDPOINT = SPEECH_URL;
            await page.click("#btnSpeech");
            await page.waitForSelector("#speechOut audio", { timeout: 15000 }).catch(() => {});
            const voice = (await page.locator("#speechOut audio").count()) ? await page.evaluate(async (src) => {
                const res = await fetch(src);
                return { status: res.status, type: res.headers.get("content-type"), size: (await res.arrayBuffer()).byteLength };
            }, await page.getAttribute("#speechOut audio", "src")) : null;
            check("Tester la voix : audio d'Azure Speech", voice?.status === 200 && voice.type === "audio/wav" && voice.size > 44 && speechCalls === 1 && await waitBanner(/Azure Speech répond/),
                JSON.stringify(voice) + " " + (await bannerText()));
            delete process.env.AZURE_SPEECH_ENDPOINT;
            check("avec endpoint : plus d'avertissement sur le voice-over", await page.$eval("#voiceWarn", (e) => e.hidden));
            await shot("1_reglages");

            // Environnements: access with the app's accounts, filming profile
            await tab("envs");
            await page.waitForSelector("#envList .card");
            await envCard("Demo repo (e2e)").locator("[data-envcheck]").click();
            check("Vérifier l'accès : compte de l'app, rôle réel, écart avec les droits déclarés",
                await waitBanner(/Accès vérifié : e2e-user \(compte e2e-user de l'app\), rôle Write\. Attention : droits déclarés « Administrer »/), await bannerText());
            check("Vérifier l'accès : pastille sur la fiche", await until(async () => (await envCard("Demo repo (e2e)").textContent()).includes("accès : e2e-user · Write")));
            await envCard("Enterprise e2e").locator("[data-envcheck]").click();
            check("Vérifier l'accès : enterprise GHE.com", await waitBanner(/Accès vérifié : molly_e2e \(compte molly_e2e de l'app\), rôle Owner\.$/), await bannerText());
            await envCard("Org inconnue").locator("[data-envcheck]").click();
            check("Vérifier l'accès : aucun compte, conseil gh auth login", await waitBanner(/Aucun compte ne répond pour e2e-tenant\.ghe\.com.*gh auth login --hostname e2e-tenant\.ghe\.com/),
                await bannerText());
            check("Vérifier l'accès : accès refusé sur la fiche", (await envCard("Org inconnue").textContent()).includes("accès refusé"));
            await envCard("Demo repo (e2e)").locator("[data-envlogin]").click();
            check("Connecter le profil : fenêtre de connexion annoncée", await waitBanner(/fenêtre Edge/), await bannerText());
            check("Connecter le profil : profil connecté sur la fiche", await until(async () => (await envCard("Demo repo (e2e)").textContent()).includes("profil : e2e-user"), 10000));
            await envCard("Demo repo (e2e)").locator("[data-envprofile]").click();
            check("Vérifier le profil : connecté", await waitBanner(/Profil de tournage connecté : e2e-user/), await bannerText());
            await envCard("Enterprise e2e").locator("[data-envprofile]").click();
            check("Vérifier le profil : non connecté", await waitBanner(/Profil de tournage non connecté/), await bannerText());
            await shot("2_environnements");

            // Nouvelle démo
            await tab("new");
            const preselected = (await action("get_state")).environments.filter((e) => e.default).length;
            check("environnements : présélection", (await page.locator("#envPick .card.on").count()) === preselected && (await page.locator("#envPick .card").count()) === ENV_COUNT + 3);
            check("environnements : pastilles d'accès et de profil", (await page.locator('#envPick .card[data-env="demo-repo"]').textContent()).includes("profil : e2e-user"));
            await page.fill("#title", "E2E interface");
            await page.fill("#scenario", "Montrer le canvas de bout en bout, sans l'app, avec des données de test.");
            await page.fill("#audience", "Équipe du Studio");
            await page.fill("#key_message", "Corriger avant la mise en production, sans ralentir les équipes.");
            await page.fill("#features", "Copilot Autofix\nCodeQL default setup");
            await page.fill("#proofs", "l'alerte passe à Fixed");
            await page.fill("#narrative_sources", "C:\\docs\\pitch.pptx");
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
            for (const id of await page.$$eval("#envPick .card", (cs) => cs.map((c) => c.dataset.env))) {
                const on = (await page.getAttribute(`#envPick .card[data-env="${id}"]`, "class")).includes("on");
                if (on !== (id === "demo-repo" || id === "copilot-app")) await page.click(`#envPick .card[data-env="${id}"]`);
            }
            check("environnements : demo-repo et copilot-app choisis", (await page.locator("#envPick .card.on").count()) === 2);
            check("app de bureau : bloc d'autorisation visible", await page.isVisible("#desktopBox"));
            await page.check("#desktopConsent");
            check("où travailler : repository de demo-repo proposé", (await page.locator('#where option[value="demo-repo"]').count()) === 1);
            await page.selectOption("#where", "demo-repo");
            await page.selectOption("#model", "claude-sonnet-5.5");
            await page.selectOption("#mode", "interactive");
            await page.click("#btnPreview");
            await page.waitForFunction(() => document.querySelector("#preview").textContent.length > 200);
            const prompt = await page.textContent("#preview");
            check("aperçu du prompt : brief complet", ["E2E interface", "Équipe du Studio", "en (", "es (", "pt-PT", "sans slides", "Les deux", "5 min", "copilot-app :",
                "window_rec", "Données fictives."].every((x) => prompt.includes(x)), prompt.slice(0, 400));
            check("aperçu du prompt : réglages (prénom, langue, voix, livraison)", ["Autorisation de Camille pour cette production", "Compte rendu final en anglais",
                "- Voix : Azure Speech https://e2e-speech.cognitiveservices.azure.com", `- Livraison : ${DELIVERY}`].every((x) => prompt.includes(x)) && !prompt.includes("Thierry"));
            check("aperçu du prompt : droits, accès et profil", ["droits : Administrer (", "accès vérifié le", "e2e-user (compte e2e-user de l'app), rôle Write ; attention",
                "profil Edge de tournage « demo-repo » : connecté (e2e-user"].every((x) => prompt.includes(x)));
            check("aperçu du prompt : cohérence", ["- Message clé : Corriger avant la mise en production", "- Features GitHub à montrer : Copilot Autofix ; CodeQL default setup",
                "- Preuves attendues à l'écran : l'alerte passe à Fixed", "jamais citées ni copiées", "- Cohérence : fiche coherence.json au cadrage"].every((x) => prompt.includes(x)));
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
            const savedBrief = (await studio.getRun(savedId)).brief;
            check("brief : champs de cohérence et livraison", savedBrief.features?.join("|") === "Copilot Autofix|CodeQL default setup" && savedBrief.narrative_sources?.[0] === "C:\\docs\\pitch.pptx"
                && savedBrief.output_dir.startsWith(DELIVERY), JSON.stringify(savedBrief).slice(0, 300));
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
            check("lancer : choix du formulaire transmis", reqArgs.session_kind === "project" && reqArgs.project_id === PROJECT && reqArgs.workspace_type === "worktree"
                && reqArgs.kickoff?.model === "claude-sonnet-5.5" && reqArgs.kickoff?.mode === "interactive" && reqArgs.name?.startsWith("Démo vidéo : E2E interface"),
                JSON.stringify(reqArgs).slice(0, 300));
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
                && await page.isChecked("#desktopConsent") && (await page.getAttribute('#voiceover button[data-v="both"]', "class")).includes("on")
                && (await page.inputValue("#features")) === "Copilot Autofix\nCodeQL default setup" && (await page.inputValue("#key_message")).startsWith("Corriger"));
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

            // a production in progress: warnings before relaunching or removing it
            const busyCard = page.locator("#runs .card", { hasText: "E2E action" });
            await busyCard.locator("[data-archive]").click();
            check("production en cours : le retrait prévient", (await busyCard.locator("[data-archive]").textContent()).includes("retirer quand même"));
            await busyCard.locator("[data-relaunch]").click();
            check("production en cours : la relance prévient", (await busyCard.locator("[data-relaunch]").textContent()).includes("une session y travaille peut-être"));

            // id written by tools/status.py --session <id>
            await studio.updateStatus(created.id, { session: BARE });
            check("id nu de status.py : lien affiché", (await until(async () => (await linkOf(busyCard)) === `ghapp://sessions/${BARE}`)) === true);
            await busyCard.locator("button[data-url]").click();
            check("id nu de status.py : la session s'ouvre", await until(() => opened().includes(`ghapp://sessions/${BARE}`)));

            // a production that waits for the user, and its coherence check
            await studio.updateStatus(created.id, { message: "Action requise : connecte-toi dans la fenêtre Edge « demo-repo »." });
            check("action requise : pastille et compteur", await until(async () => (await busyCard.textContent()).includes("action requise")
                && (await page.textContent("#actionCount")) === "1 action" && await page.isVisible("#actionCount")));
            await studio.updateStatus(created.id, { coherence: { ok: false, stage: "storyboard", errors: 2, warnings: 1, problems: ["S1 : affirmation non vérifiée dite par la narration"] } });
            check("cohérence : pastille et problèmes", await until(async () => (await busyCard.textContent()).includes("cohérence : 2 problème(s) (storyboard)")
                && (await busyCard.locator("details summary", { hasText: "Cohérence" }).count()) === 1));

            await shot("3_productions");
            // a production whose session stopped without saying so: « sans nouvelle », forced removal
            const stale = await action("create_brief", { brief: { ...brief, title: "E2E sans nouvelle" } });
            await studio.writeJson(join(TMP, "data", "runs", stale.id, "status.json"), { phase: "cadrage", message: "Projet créé", updated: new Date(Date.now() - 5 * 36e5).toISOString() });
            const staleCard = page.locator("#runs .card", { hasText: "E2E sans nouvelle" });
            check("sans nouvelle depuis 5 h", await until(async () => (await staleCard.count()) === 1 && (await staleCard.textContent()).includes("sans nouvelle depuis 5 h")));
            await staleCard.locator("[data-archive]").click();
            check("retrait forcé : avertissement", (await staleCard.locator("[data-archive]").textContent()).includes("Phase « cadrage » : retirer quand même ?"));
            await staleCard.locator("[data-archive]").click();
            check("retrait forcé : production retirée", await waitBanner(/retirée de la liste/) && await until(async () => (await staleCard.count()) === 0)
                && existsSync(join(TMP, "data", "archive", stale.id, "brief.json")), await bannerText());

            // Environnements: form
            await tab("envs");
            await page.waitForSelector("#envList .card");
            check("Environnements : fiches listées", (await page.locator("#envList .card").count()) === ENV_COUNT + 3);
            const link = page.locator("#envList a.lnk[data-url]").first();
            const target = await link.getAttribute("data-url");
            await link.click();
            check("Environnements : lien ouvert", await until(() => opened().includes(target)), target);
            await envCard("Org e2e").locator("[data-envedit]").click();
            check("Modifier : formulaire rempli", (await page.inputValue("#e_id")) === "e2e-org" && (await page.inputValue("#e_kind")) === "organization"
                && (await page.inputValue("#e_access")) === "" && (await page.textContent("#envFormTitle")).includes("Org e2e"));
            check("Modifier : comptes de l'app proposés", (await page.locator("#accountList option").count()) === 2);
            await page.fill("#e_label", "Org e2e modifiée");
            await page.selectOption("#e_access", "contribute");
            check("Modifier : aide du niveau de droits", (await page.textContent("#e_accessHelp")).includes("pull requests"));
            await page.check("#e_create");
            await page.click("#btnEnvSave");
            check("Modifier : fiche enregistrée", await waitBanner(/Org e2e modifiée/) && await until(async () => (await envCard("Org e2e modifiée").count()) === 1), await bannerText());
            const modified = (await studio.loadEnvironments()).find((e) => e.id === "e2e-org");
            check("Modifier : droits enregistrés", modified.access === "contribute" && modified.can_create === true && modified.can_bypass === false, JSON.stringify(modified));
            check("Modifier : pastille des droits", (await envCard("Org e2e modifiée").textContent()).includes("Contribuer"));
            await page.selectOption("#e_kind", "app");
            check("type app de bureau : champs de l'app affichés", await page.isVisible("#appFields"));
            await page.click("#btnEnvReset");
            check("Vider le formulaire", (await page.inputValue("#e_id")) === "" && (await page.inputValue("#e_kind")) === "repository" && !(await page.isVisible("#appFields"))
                && (await page.inputValue("#e_access")) === "read" && !(await page.isChecked("#e_create")));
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
            check("app de bureau : pas de vérification d'accès", (await envCard("App e2e").locator("[data-envcheck]").count()) === 0);
            const del = envCard("Org e2e modifiée").locator("[data-envdel]");
            await del.click();
            check("Supprimer : le premier clic demande confirmation", (await del.textContent()).includes("Confirmer"));
            await del.click();
            check("Supprimer : fiche retirée", await waitBanner(/Environnement retiré/) && await until(async () => (await envCard("Org e2e modifiée").count()) === 0),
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
            const focus = await action("focus", { tab: "settings" });
            check("action focus : onglet Réglages affiché", focus.listeners >= 1 && await until(() => page.isVisible("#tab-settings")));
            const prefill = await action("prefill_form", { brief: { title: "Prérempli par l'agent", scenario: "Scénario prérempli par une action d'agent.",
                languages: ["fr"], environments: ["demo-repo"], duration_tier: "1", voiceover: "without", key_message: "Message de l'agent" } });
            check("action prefill_form : formulaire prérempli", prefill.listeners >= 1 && await until(async () => (await page.inputValue("#title")) === "Prérempli par l'agent")
                && await page.isVisible("#tab-new") && !(await page.isVisible("#voices")) && (await page.locator("#envPick .card.on").count()) === 1
                && (await page.inputValue("#key_message")) === "Message de l'agent");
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
speech.close();
console.log(report.join("\n"));
const failed = report.filter((l) => l.startsWith("FAIL")).length;
const skipped = report.some((l) => l.startsWith("SKIP"));
console.log(failed ? `${failed} check(s) failed` : `OK (${report.filter((l) => l.startsWith("OK")).length} checks${skipped ? ", interface non testée" : ""})`);
process.exit(failed ? 1 : 0);
