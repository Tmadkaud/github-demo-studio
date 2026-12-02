// Domain logic of the « Studio démos GitHub » canvas: environments, briefs/runs,
// kickoff prompt, launch of a production session, lexicon and pronunciation test.
// Data: ~/.copilot/github-demo-studio (environments.json, runs/<id>/, lexicon.user.json, pron/).
// The production itself is done by the github-demo-video skill in another app session.
import { readFile, writeFile, mkdir, rename, readdir, stat, rm } from "node:fs/promises";
import { existsSync } from "node:fs";
import { dirname, join, resolve, sep } from "node:path";
import { homedir } from "node:os";
import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

export const HOME = homedir();
export const COPILOT_HOME = process.env.COPILOT_HOME || join(HOME, ".copilot");
export const DATA_ROOT = process.env.GITHUB_DEMO_STUDIO_HOME || join(COPILOT_HOME, "github-demo-studio");
export const RUNS = join(DATA_ROOT, "runs");
export const ARCHIVE = join(DATA_ROOT, "archive");
export const ENV_FILE = join(DATA_ROOT, "environments.json");
export const USER_LEXICON = join(DATA_ROOT, "lexicon.user.json");
export const PRON_DIR = join(DATA_ROOT, "pron");
// Skill of the same checkout as this canvas (repository: .github/extensions/<canvas> -> skills/github-demo-video): the
// canvas of a branch shows that branch's lexicon and tests its pronunciations; otherwise the installed personal skill.
const CHECKOUT_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
const CHECKOUT_SKILL = join(CHECKOUT_ROOT, "skills", "github-demo-video");
export const INSTALLED_SKILL = join(COPILOT_HOME, "skills", "github-demo-video");
export const INSTALLED_EXTENSION = join(COPILOT_HOME, "extensions", "github-demo-studio", "extension.mjs");
export const BRANCH_CANVAS_MARKER = ".branch-canvas";
export const SKILL = existsSync(join(CHECKOUT_SKILL, "SKILL.md")) ? CHECKOUT_SKILL : INSTALLED_SKILL;
// Productions use the installed skill (main clone, branch main) when there is one: a production outlives the session
// that launches it, and the worktree of that session disappears when the session is archived.
export const PRODUCTION_SKILL = existsSync(join(INSTALLED_SKILL, "SKILL.md")) ? INSTALLED_SKILL : SKILL;
export const LEXICON = join(SKILL, "lexicon", "lexicon.json");
export const DOWNLOADS = join(HOME, "Downloads");

export const LANGS = { fr: "Français", en: "English", es: "Español", pt: "Português" };
export const TIERS = [
    { id: "1", label: "1 min", hint: "1 vidéo, 4 à 7 scènes" },
    { id: "3", label: "3 min", hint: "1 vidéo, 10 à 14 scènes" },
    { id: "5", label: "5 min", hint: "1 vidéo en chapitres" },
    { id: "15", label: "15 min", hint: "série : intro + 3 à 5 vidéos" },
    { id: "30", label: "30 min", hint: "parcours : 6 à 8 vidéos + run-sheet" },
    { id: "30+", label: "Plus", hint: "bibliothèque de modules + guide" },
];
export const MODES = ["autopilot", "interactive", "plan"];
export const VOICEOVER = [
    { id: "with", label: "Avec voice-over", hint: "narration ; la durée des scènes suit la voix" },
    { id: "without", label: "Sans voice-over", hint: "piste muette ; la durée suit le temps de lecture des textes à l'écran" },
    { id: "both", label: "Les deux", hint: "une version narrée et une version sans voice-over de chaque vidéo" },
];
export const MODELS = [
    { id: "", label: "Modèle de cette session (hérité)" },
    { id: "auto", label: "Auto" },
    { id: "claude-opus-5.5", label: "Claude Opus 5.5" },
    { id: "claude-sonnet-5.5", label: "Claude Sonnet 5.5" },
    { id: "gpt-6.2-sol", label: "GPT-6.2 Sol" },
];

export class StudioError extends Error {
    constructor(code, message) {
        super(message);
        this.code = code;
    }
}

export const CANVAS_NAME = "Studio démos GitHub";

function isInstalledCopy(extensionPath) {
    const own = resolve(String(extensionPath).replace(/^\\\\\?\\/, ""));
    return own.toLowerCase().startsWith((resolve(COPILOT_HOME, "extensions") + sep).toLowerCase());
}

// A session on the github-demo-studio repository loads two copies of this extension: the installed one
// (~/.copilot/extensions, branch main of the main clone) and the repository's own (.github/extensions, the session's
// branch). Both are discovered (SDK docs/agent-author.md; seen on 02/12/2026). The second one shows its branch in its name.
export function canvasLabel(extensionPath, branchOf = gitBranch) {
    if (isInstalledCopy(extensionPath)) return CANVAS_NAME;
    const own = resolve(String(extensionPath).replace(/^\\\\\?\\/, ""));
    return `${CANVAS_NAME} (branche ${branchOf(dirname(own)) || "du repository"})`;
}

// The copy of a checkout declares its canvas only when the canvas is not installed, or when the checkout has a
// .branch-canvas file (to try a branch's canvas in the app). Otherwise each session on the repository showed two
// « Studio démos GitHub », the second one as old as its worktree: on 02/12/2026, productions were launched from a
// worktree's copy older than the fix of the launch.
export function declaresCanvas(extensionPath, exists = existsSync) {
    if (isInstalledCopy(extensionPath)) return true;
    return !exists(INSTALLED_EXTENSION) || exists(join(CHECKOUT_ROOT, BRANCH_CANVAS_MARKER));
}

function gitBranch(dir) {
    const r = spawnSync("git", ["rev-parse", "--abbrev-ref", "HEAD"], { cwd: dir, encoding: "utf8", timeout: 3000, windowsHide: true });
    return r.status === 0 ? r.stdout.trim() : "";
}

// Environments known on 29/11/2026 (given by Thierry on 25/11/2026). Seeded once; editable in the canvas.
const DEFAULT_ENVIRONMENTS = [
    {
        id: "bassoon",
        label: "OctoCAT Supply (bassoon) + Project #4574",
        kind: "repository",
        host: "github.com",
        url: "https://github.com/octodemo/octocat_supply-symmetrical-bassoon",
        extra_urls: ["https://github.com/orgs/octodemo/projects/4574/views/1"],
        account: "Tmadkaud",
        gh_env: "",
        content: "Rempli : application OctoCAT Supply, issues, pull requests et Project avec des données fictives.",
        permissions: "Écriture : ce repository et le Project #4574 seulement. Le reste de l'organisation octodemo est en lecture seule.",
        app_project_id: "48af413a-54e8-4859-8930-cf598f8a47a5",
        local_path: join(HOME, "source", "repos", "octocat_supply-symmetrical-bassoon"),
        edge_profile: "bassoon",
        default: true,
    },
    {
        id: "aniakea",
        label: "Enterprise aniakea (github.com)",
        kind: "enterprise",
        host: "github.com",
        url: "https://github.com/enterprises/aniakea",
        extra_urls: [],
        account: "",
        gh_env: "",
        content: "Vide : partir de zéro (organisations, repositories, données fictives à créer).",
        permissions: "Environnement personnel de Thierry. Compte à préciser : aucun compte gh configuré ne voit d'organisation de cette enterprise (vérifié le 29/11/2026, jeton sans read:enterprise).",
        app_project_id: "",
        local_path: "",
        edge_profile: "aniakea",
        default: true,
    },
    {
        id: "aniakea-eu",
        label: "Enterprise aniakea-eu (GHE.com, résidence des données UE)",
        kind: "enterprise",
        host: "aniakea-eu.ghe.com",
        url: "https://aniakea-eu.ghe.com/enterprises/aniakea-eu/",
        extra_urls: [],
        account: "molly",
        gh_env: "GH_HOST=aniakea-eu.ghe.com GH_TOKEN=$COPILOT_GH_ACCOUNT_aniakea_2D_eu_2E_ghe_2E_com_molly",
        content: "Vide : le compte molly ne voit aucune organisation ni aucun repository (vérifié le 29/11/2026).",
        permissions: "Environnement personnel de Thierry (SSO Entra ID). Création libre ; ne rien supprimer sans accord.",
        app_project_id: "",
        local_path: "",
        edge_profile: "aniakea-eu",
        default: true,
    },
    {
        id: "copilot-app",
        label: "GitHub Copilot app (ce PC)",
        kind: "app",
        host: "",
        url: "",
        extra_urls: [],
        account: "Tmadkaud",
        gh_env: "",
        content: "L'app de bureau elle-même : conversations, sessions d'agents, canvas, vues My work (pull requests, issues) des repositories configurés.",
        permissions: "Pilotée seulement par ses outils natifs (navigate_to, navigate_to_my_work, navigate_to_github_item, open_canvas, create_session, send_session_message…) depuis une conversation de scène, un Project ou la conversation de production. Computer Use refuse l'app : ni clic ni observation de l'app, prise automatique non regardée par l'agent (à valider par Thierry). Lecture seule sur GitHub sauf environnement qui l'autorise.",
        app_project_id: "",
        local_path: "",
        edge_profile: "copilot-app",
        app_id: "com.github.githubapp",
        window_title: "GitHub Copilot",
        observe: "blind",
        drive: "native-tools",
        recorder: "window_rec",
        default: true,
    },
];

const ENV_FIELDS = ["id", "label", "kind", "host", "url", "extra_urls", "account", "gh_env", "content", "permissions", "app_project_id",
    "local_path", "edge_profile", "app_id", "window_title", "observe", "drive", "recorder", "default"];
export const SEEDED_FILE = join(DATA_ROOT, "seeded.json");
const BLOCKED_APPS = ["com.github.githubapp"]; // refused by Computer Use (built-in safety policy, verified 25/11 and 30/11/2026)

// ---------- files ----------

export async function readJson(path, fallback) {
    try {
        return JSON.parse((await readFile(path, "utf8")).replace(/^\uFEFF/, ""));
    } catch (e) {
        if (fallback !== undefined && (e.code === "ENOENT" || e instanceof SyntaxError)) return fallback;
        throw e;
    }
}

export async function writeJson(path, data) {
    await mkdir(resolve(path, ".."), { recursive: true });
    const tmp = `${path}.${process.pid}.tmp`;
    await writeFile(tmp, JSON.stringify(data, null, 1), "utf8");
    await rename(tmp, path);
}

// ---------- environments ----------

export async function loadEnvironments() {
    if (!existsSync(ENV_FILE)) await writeJson(ENV_FILE, DEFAULT_ENVIRONMENTS);
    let list = await readJson(ENV_FILE, []);
    list = Array.isArray(list) ? list : [];
    // Defaults added after the first run (e.g. copilot-app, 30/11/2026) are seeded once; a deleted one stays deleted.
    const seeded = new Set((await readJson(SEEDED_FILE, { ids: [] })).ids || []);
    const missing = DEFAULT_ENVIRONMENTS.filter((e) => !seeded.has(e.id) && !list.some((x) => x.id === e.id));
    if (missing.length) {
        list = [...list, ...missing];
        await writeJson(ENV_FILE, list);
    }
    const ids = [...new Set([...seeded, ...DEFAULT_ENVIRONMENTS.map((e) => e.id), ...list.map((e) => e.id)])];
    if (ids.length !== seeded.size) await writeJson(SEEDED_FILE, { ids });
    return list;
}

export function isApp(env) {
    return env?.kind === "app";
}

export async function saveEnvironment(input) {
    const env = {};
    for (const k of ENV_FIELDS) if (input[k] !== undefined) env[k] = input[k];
    env.id = String(env.id || "").trim().toLowerCase();
    if (!/^[a-z0-9][a-z0-9-]{0,39}$/.test(env.id)) throw new StudioError("bad_env_id", "Identifiant : lettres minuscules, chiffres et tirets (40 max).");
    if (!String(env.label || "").trim()) throw new StudioError("bad_env", "Le nom de l'environnement est obligatoire.");
    env.extra_urls = Array.isArray(env.extra_urls) ? env.extra_urls.map(String).filter(Boolean)
        : String(env.extra_urls || "").split(/\s+/).filter(Boolean);
    env.default = !!env.default;
    for (const k of ["label", "kind", "host", "url", "account", "gh_env", "content", "permissions", "app_project_id", "local_path", "edge_profile",
        "app_id", "window_title", "observe", "drive", "recorder"]) {
        env[k] = String(env[k] ?? "").trim();
    }
    env.edge_profile ||= env.id;
    if (env.kind === "app") {
        if (!env.window_title) throw new StudioError("bad_env", "App de bureau : indique le titre de la fenêtre à enregistrer (ex. GitHub Copilot).");
        env.recorder ||= "window_rec";
        env.observe = env.observe === "open" ? "open" : "blind";
        if (BLOCKED_APPS.includes(env.app_id)) env.observe = "blind";
        env.drive = env.drive === "computer-use" && env.observe === "open" ? "computer-use" : "native-tools";
    } else {
        for (const k of ["app_id", "window_title", "observe", "drive", "recorder"]) delete env[k];
    }
    const list = await loadEnvironments();
    const i = list.findIndex((e) => e.id === env.id);
    if (i >= 0) {
        list[i] = { ...list[i], ...env };
        if (env.kind !== "app") for (const k of ["app_id", "window_title", "observe", "drive", "recorder"]) delete list[i][k];
    } else list.push(env);
    await writeJson(ENV_FILE, list);
    return env;
}

export async function deleteEnvironment(id) {
    const list = await loadEnvironments();
    const next = list.filter((e) => e.id !== id);
    if (next.length === list.length) throw new StudioError("unknown_env", `Environnement inconnu : ${id}`);
    await writeJson(ENV_FILE, next);
    return { deleted: id };
}

// ---------- lexicon ----------

// Same rules as tools/lexicon.py (spoken_text): a respelling covers the term, its spelling variants and plural;
// a term without its own respelling is read with the respellings of its words.
const squash = (s) => String(s).toLowerCase().replace(/[\s-]+/g, "");
function sameWord(form, base) {
    const f = squash(form), b = squash(base);
    return f === b || f === b + "s" || f === b + "es" || (b.endsWith("y") && f === b.slice(0, -1) + "ies");
}
const escRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function readings(terms, lang) {
    const key = `say_${lang}`;
    const alts = [];
    for (const t of terms) {
        const say = t[key];
        if (!say || t.re) continue;
        for (const form of [t.t, ...(t.forms || [])]) if (sameWord(form, t.t)) alts.push({ form, t, say });
    }
    alts.sort((a, b) => b.form.length - a.form.length);
    const rx = alts.length ? new RegExp(`(?<![\\w-])(?:${alts.map((a) => escRe(a.form)).join("|")})(?![\\w-])`, "gi") : null;
    const spoken = (text) => !rx ? text : text.replace(rx, (m) => {
        const a = alts.find((x) => (x.t.case ? x.form === m : x.form.toLowerCase() === m.toLowerCase()));
        if (!a || squash(a.say) === squash(a.t.t)) return m;
        let say = a.say;
        const base = a.t.t.toLowerCase();
        if (m.toLowerCase() !== base && m.toLowerCase().endsWith("s") && !base.endsWith("s") && !say.toLowerCase().endsWith("s")) say += "s";
        return say;
    });
    for (const t of terms) {
        t.reading ||= {};
        const say = t[key];
        if (say) t.reading[lang] = squash(say) === squash(t.t) ? { kind: "plain" } : { kind: "say", text: say };
        else if (!t.re) {
            const s = spoken(t.t);
            t.reading[lang] = s !== t.t ? { kind: "composed", text: s } : { kind: "plain" };
        } else t.reading[lang] = { kind: "plain" };
    }
}

export async function loadLexicon() {
    const base = await readJson(LEXICON, null);
    if (!base) throw new StudioError("skill_missing", `Lexique introuvable : ${LEXICON} (skill github-demo-video absente ?)`);
    const user = await readJson(USER_LEXICON, { terms: [], avoid: {} });
    const userTerms = new Set((user.terms || []).map((t) => t.t));
    const terms = [...base.terms.filter((t) => !userTerms.has(t.t)), ...(user.terms || []).map((t) => ({ ...t, user: true }))];
    for (const lang of ["fr", "es", "pt"]) readings(terms, lang);
    const voices = {};
    for (const [code, info] of Object.entries(base.languages)) {
        voices[code] = { name: info.name, voice: info.voice, voices: info.voices, wpm: info.wpm, terms_mode: code === "en" ? "en" : info.terms_mode || "native" };
    }
    return { terms, voices, avoid: base.avoid, updated: base.updated };
}

export async function addUserTerm({ term, cat = "jargon", say = "", native = false, note = "", say_fr = "", say_es = "", say_pt = "" }) {
    term = String(term || "").trim();
    if (!term || term.length > 60) throw new StudioError("bad_term", "Terme vide ou trop long (60 caractères max).");
    const user = await readJson(USER_LEXICON, { terms: [], avoid: {} });
    const previous = (user.terms || []).find((t) => t.t === term) || {};
    user.terms = (user.terms || []).filter((t) => t.t !== term);
    const entry = { t: term, cat: ["product", "jargon", "ui", "acronym"].includes(cat) ? cat : previous.cat || "jargon" };
    for (const k of ["forms", "case", "re", "g"]) if (previous[k] !== undefined) entry[k] = previous[k];
    if (String(say).trim()) entry.say = String(say).trim();
    for (const [code, value] of Object.entries({ fr: say_fr, es: say_es, pt: say_pt })) {
        const v = String(value || "").trim().slice(0, 80);
        if (v) entry[`say_${code}`] = v;
        else if (previous[`say_${code}`]) entry[`say_${code}`] = previous[`say_${code}`];
    }
    if (native) entry.en = false;
    if (String(note).trim()) entry.note = String(note).trim();
    user.terms.push(entry);
    user.avoid ||= {};
    await writeJson(USER_LEXICON, user);
    return entry;
}

// Respelling read by the native voice, saved in the personal lexicon (overrides the skill lexicon).
export async function setUserReading(term, lang, say) {
    term = String(term || "").trim();
    if (!["fr", "es", "pt"].includes(lang)) throw new StudioError("bad_lang", "Lecture native : fr, es ou pt.");
    const lex = await loadLexicon();
    const base = lex.terms.find((t) => t.t.toLowerCase() === term.toLowerCase());
    if (!base) throw new StudioError("unknown_term", `Terme absent du lexique : ${term} (ajoute-le d'abord).`);
    const user = await readJson(USER_LEXICON, { terms: [], avoid: {} });
    user.terms = (user.terms || []).filter((t) => t.t !== base.t);
    const entry = Object.fromEntries(Object.entries(base).filter(([k]) => k !== "user"));
    const v = String(say || "").trim().slice(0, 80);
    if (v) entry[`say_${lang}`] = v;
    else entry[`say_${lang}`] = base.t; // « tel quel » : read as written
    user.terms.push(entry);
    user.avoid ||= {};
    await writeJson(USER_LEXICON, user);
    return entry;
}

export async function removeUserTerm(term) {
    const user = await readJson(USER_LEXICON, { terms: [], avoid: {} });
    const before = (user.terms || []).length;
    user.terms = (user.terms || []).filter((t) => t.t !== term);
    if (user.terms.length === before) throw new StudioError("unknown_term", `Terme personnel inconnu : ${term}`);
    await writeJson(USER_LEXICON, user);
    return { removed: term };
}

// ---------- briefs and runs ----------

export function slugify(s) {
    return String(s).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48) || "demo";
}

export function today() {
    const d = new Date();
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export async function validateBrief(input) {
    const title = String(input.title || "").trim();
    const scenario = String(input.scenario || "").trim();
    if (!title) throw new StudioError("bad_brief", "Donne un titre à la démo.");
    if (scenario.length < 20) throw new StudioError("bad_brief", "Décris le scénario (20 caractères au moins).");
    const languages = [...new Set((input.languages || []).map(String))].filter((l) => LANGS[l]);
    if (!languages.length) throw new StudioError("bad_brief", "Choisis au moins une langue.");
    const tier = String(input.duration_tier || "3");
    if (!TIERS.some((t) => t.id === tier)) throw new StudioError("bad_brief", `Durée inconnue : ${tier}`);
    const envs = await loadEnvironments();
    const ids = [...new Set((input.environments || []).map(String))];
    const unknown = ids.filter((id) => !envs.some((e) => e.id === id));
    if (unknown.length) throw new StudioError("bad_brief", `Environnement inconnu : ${unknown.join(", ")}`);
    if (!ids.length) throw new StudioError("bad_brief", "Choisis au moins un environnement.");
    const lex = await loadLexicon();
    const voices = {};
    for (const l of languages) {
        const v = String((input.voices || {})[l] || "").trim() || lex.voices[l]?.voice;
        if (v && lex.voices[l]?.voices && !lex.voices[l].voices.includes(v)) throw new StudioError("bad_brief", `Voix inconnue pour ${l} : ${v}`);
        voices[l] = v;
    }
    const brief = {
        title,
        scenario,
        audience: String(input.audience || "").trim(),
        languages,
        voices,
        slides: input.slides !== false && input.slides !== "false",
        voiceover: VOICEOVER.some((v) => v.id === input.voiceover) ? input.voiceover : "with",
        duration_tier: tier,
        environments: ids,
        environment_details: ids.map((id) => envs.find((e) => e.id === id)),
        notes: String(input.notes || "").trim(),
    };
    if (brief.environment_details.some(isApp)) brief.desktop_consent = input.desktop_consent === true || input.desktop_consent === "true";
    if (languages.includes("pt") && input.pt_locale === "pt-PT") brief.locales = { pt: "pt-PT" };
    return brief;
}

export async function saveBrief(input, { runId } = {}) {
    const brief = await validateBrief(input);
    let id = runId;
    if (!id) {
        const base = `${today()}-${slugify(brief.title)}`;
        id = base;
        for (let n = 2; existsSync(join(RUNS, id)); n++) id = `${base}-${n}`;
    }
    const dir = runDir(id);
    const previous = await readJson(join(dir, "brief.json"), {});
    brief.id = id;
    brief.created = previous.created || new Date().toISOString();
    brief.updated = new Date().toISOString();
    brief.output_dir = previous.output_dir || join(DOWNLOADS, today(), id);
    for (const d of ["storyboards", "edits", "clips", "tours", "build", "out"]) await mkdir(join(dir, d), { recursive: true });
    await writeJson(join(dir, "brief.json"), brief);
    const st = await readJson(join(dir, "status.json"), null);
    if (!st) await writeJson(join(dir, "status.json"), { phase: "brief", message: "Brief enregistré, production non lancée", progress: 0, updated: new Date().toISOString() });
    return { id, dir, brief };
}

async function listOutputs(dir, outputDir) {
    const files = [];
    for (const root of [outputDir, join(dir, "out")]) {
        if (!root || !existsSync(root)) continue;
        for (const sub of await readdir(root, { withFileTypes: true }).catch(() => [])) {
            if (sub.isDirectory()) {
                for (const f of await readdir(join(root, sub.name)).catch(() => [])) {
                    if (/\.(mp4|mp3|docx|pdf|txt|md)$/i.test(f)) files.push({ name: `${sub.name}/${f}`, path: join(root, sub.name, f) });
                }
            } else if (/\.(mp4|mp3|docx|pdf|txt|md)$/i.test(sub.name)) files.push({ name: sub.name, path: join(root, sub.name) });
        }
        if (files.length) break;
    }
    return files;
}

export async function listRuns() {
    if (!existsSync(RUNS)) return [];
    const out = [];
    for (const d of await readdir(RUNS, { withFileTypes: true })) {
        if (!d.isDirectory()) continue;
        const dir = join(RUNS, d.name);
        const brief = await readJson(join(dir, "brief.json"), null);
        if (!brief) continue;
        const status = await readJson(join(dir, "status.json"), {});
        if (status.session) status.session = sessionUrl(status.session);
        const project = await readJson(join(dir, "project.json"), {});
        const outputDir = project.output_dir || brief.output_dir;
        out.push({
            id: d.name,
            dir,
            title: brief.title,
            created: brief.created,
            languages: brief.languages,
            slides: brief.slides,
            voiceover: brief.voiceover || project.voiceover || "with",
            duration_tier: brief.duration_tier,
            environments: brief.environments,
            status,
            output_dir: outputDir,
            output_exists: !!outputDir && existsSync(outputDir),
            outputs: await listOutputs(dir, outputDir),
        });
    }
    // Dates are written as UTC by the canvas and with the local offset by tools/status.py: compare instants, not strings.
    const when = (r) => Date.parse(r.status.updated || r.created || "") || 0;
    return out.sort((a, b) => when(b) - when(a));
}

function runDir(id) {
    id = String(id || "");
    if (!/^[A-Za-z0-9][\w.-]{0,119}$/.test(id) || id.includes("..")) throw new StudioError("unknown_run", `Production inconnue : ${id}`);
    return join(RUNS, id);
}

export async function getRun(id) {
    const dir = runDir(id);
    const brief = await readJson(join(dir, "brief.json"), null);
    if (!brief) throw new StudioError("unknown_run", `Production inconnue : ${id}`);
    return { id, dir, brief, status: await readJson(join(dir, "status.json"), {}) };
}

// Phases after which no session writes in the run any more: the run can leave the list (folder moved to archive/).
export const ARCHIVABLE = ["brief", "bloqué", "terminé", "à valider", "à vérifier", "à filmer"];

export async function archiveRun(id) {
    const { dir, status } = await getRun(id);
    if (status.phase && !ARCHIVABLE.includes(status.phase)) {
        throw new StudioError("run_active", `Production en cours (phase « ${status.phase} ») : retire-la une fois terminée ou bloquée.`);
    }
    await mkdir(ARCHIVE, { recursive: true });
    let to = join(ARCHIVE, id);
    for (let n = 2; existsSync(to); n++) to = join(ARCHIVE, `${id}-${n}`);
    await rename(dir, to);
    return { archived: id, to };
}

export async function updateStatus(id, fields) {
    const { dir, status } = await getRun(id);
    const next = { ...status, ...fields, updated: new Date().toISOString() };
    if (fields.message) next.log = [...(status.log || []), { at: next.updated, phase: next.phase, message: fields.message }].slice(-50);
    await writeJson(join(dir, "status.json"), next);
    return next;
}

function tierText(id) {
    const t = TIERS.find((x) => x.id === id);
    return t ? `${t.label} (${t.hint})` : id;
}

function voiceoverText(id) {
    const v = VOICEOVER.find((x) => x.id === (id || "with"));
    return v ? `${v.label} (${v.hint})` : id;
}

export function kickoffPrompt(brief, dir) {
    const tools = join(PRODUCTION_SKILL, "tools");
    const envLines = (brief.environment_details || []).map((e) => isApp(e)
        ? `  - ${e.id} : ${e.label} | app de bureau, fenêtre « ${e.window_title || "?"} », ${e.observe === "open" ? "observable par Computer Use" : "prise aveugle (Computer Use refuse l'app)"}`
          + `, pilotage ${e.drive || "native-tools"}, enregistrement ${e.recorder || "window_rec"} | contenu : ${e.content || "?"} | droits : ${e.permissions || "?"}`
        : `  - ${e.id} : ${e.label} | ${e.url}${e.extra_urls?.length ? " + " + e.extra_urls.join(" ") : ""} | compte ${e.account || "à préciser"}`
          + `${e.gh_env ? ` (gh : ${e.gh_env})` : ""} | contenu : ${e.content || "?"} | droits : ${e.permissions || "?"}`
          + `${e.app_project_id ? ` | repository dans l'app : ${e.app_project_id}` : ""}`);
    const apps = (brief.environment_details || []).filter(isApp);
    const windows = apps.map((e) => `« ${e.window_title} »`).join(", ");
    const desktopLines = apps.length ? [
        `- Séquences hors navigateur (${apps.map((e) => e.label).join(", ")}) : prise automatique de references/hors-navigateur.md, sans personne dans la boucle. window_rec (capture/window_rec.mjs, Edge dédié) enregistre la seule fenêtre ${windows}, sans son (tools/desktop_take.py recwait, puis stop) ; une conversation de scène, un Project (send_session_message) ou ta propre conversation pilote l'app avec ses outils (navigate_to_my_work, navigate_to_github_item, open_canvas…) ; tools/desktop_take.py cut monte la prise d'après les journaux. Le PC doit rester déverrouillé pendant la prise.`,
        "- Computer Use refuse la GitHub Copilot app : ne l'actionne et ne l'observe jamais, ni par Computer Use ni autrement, et ne regarde pas ses enregistrements (ni planche, ni frame, ni still, ni OCR) ; la vidéo finit « à valider » par Thierry.",
        "- Les sessions lancées pendant une prise ont des effets réels (pull requests, automations, questions en attente) : seulement là où l'environnement l'autorise ; ne fusionne rien, ne réponds pas à leurs questions à la place de Thierry, et liste ces effets dans le compte rendu.",
        brief.desktop_consent
            ? `- Autorisation de Thierry pour cette production : tu peux enregistrer automatiquement la seule fenêtre ${windows} avec window_rec, sans son.`
            : "- Thierry n'a pas autorisé l'enregistrement automatique dans le brief : demande son accord avant de lancer window_rec ; s'il est absent, tournage à deux ou statut « à filmer ».",
    ] : [
        "- Séquences dans la GitHub Copilot app : l'environnement copilot-app n'est pas dans le brief ; si le scénario en a besoin, signale-le (prise automatique : references/hors-navigateur.md) ou prépare un tournage à deux (statut « à filmer »).",
    ];
    const langs = brief.languages.map((l) => `${l} (${brief.voices?.[l] || "voix par défaut"}${l === "pt" && brief.locales?.pt ? `, ${brief.locales.pt}` : ""})`).join(", ");
    return [
        `Utilise la skill github-demo-video pour produire la démo vidéo décrite par ce brief, de bout en bout. Skill : ${join(PRODUCTION_SKILL, "SKILL.md")} (lis-le en entier et suis-le ; outils dans ${tools}).`,
        "",
        `Brief : ${join(dir, "brief.json")} (lis-le en entier).`,
        `Projet : ${dir}. Commence par : python "${join(tools, "new_project.py")}" --brief "${join(dir, "brief.json")}" (idempotent).`,
        "",
        "Résumé du brief :",
        `- Titre : ${brief.title}`,
        `- Scénario : ${brief.scenario}`,
        brief.audience ? `- Public : ${brief.audience}` : null,
        `- Langues : ${langs}`,
        `- Slides : ${brief.slides ? "avec slides (hook, text, data, outro)" : "sans slides (uniquement des séquences filmées)"}`,
        `- Voice-over : ${voiceoverText(brief.voiceover)}`,
        `- Durée : palier ${tierText(brief.duration_tier)}`,
        "- Environnements :",
        ...envLines,
        brief.notes ? `- Notes : ${brief.notes}` : null,
        `- Livraison : ${brief.output_dir}`,
        "",
        "Consignes :",
        `- Suis le déroulé de la skill et mets l'avancement à jour à chaque étape : python "${join(tools, "status.py")}" "${dir}" --phase <phase> --message "..." [--progress 0.5] (le canvas Studio démos GitHub l'affiche).`,
        "- Termes techniques écrits en anglais (lexique de la skill) : lexicon.py lint à 0 issue avant la voix. À l'oral, en fr/es/pt, la voix garde son accent natif (pas de bascule en anglais) ; nouveaux termes : pron_tune.py --project --out puis pron_context.py --project --tune --apply user, avant la synthèse.",
        "- Respecte les droits de chaque environnement ; aucune UI interne à l'écran ; tout chiffre doit être réel et sourcé.",
        ...desktopLines,
        "- Compte rendu final en français : vidéos et durées, réel / mis en scène, séquences à valider, limites, liens.",
    ].filter((l) => l !== null).join("\n");
}

export function sessionLink(text) {
    return typeof text === "string" ? text.match(/\bghapp:\/\/sessions\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b/i)?.[0] : undefined;
}

// tools/status.py --session takes a session id or its ghapp:// link: the canvas opens the link.
export function sessionUrl(value) {
    const s = String(value ?? "").trim();
    if (/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(s)) return `ghapp://sessions/${s}`;
    return sessionLink(s) || "";
}

// First message of the production session when the agent of the canvas's conversation creates it: short, so that the
// agent copies it exactly. The full prompt is in kickoff.md, next to the brief.
function shortKickoff(brief, dir) {
    return `Utilise la skill github-demo-video pour produire la démo vidéo « ${brief.title} » : lis d'abord en entier ${join(dir, "kickoff.md")} (brief, consignes, chemins des outils), puis suis-le.`;
}

function agentRequest(args) {
    return [
        `${CANVAS_NAME} (canvas) : crée la session de production de cette démo.`,
        "Appelle l'outil create_session une seule fois, avec exactement ces arguments (JSON) :",
        JSON.stringify(args, null, 1),
        "Ne fais pas le travail de production dans cette conversation. Réponds seulement par le lien de la session créée, ou par l'erreur.",
    ].join("\n");
}

function toolError(result) {
    if (typeof result === "string") return result;
    return String(result?.error || result?.textResultForLlm || result?.resultType || "réponse vide");
}

// Records the link of the production session when the agent of the canvas's conversation creates it (route "agent").
const LINK_WAIT_MS = 15 * 60 * 1000;
function watchCreatedSession(session, id, name, kickoffFile, waitMs = LINK_WAIT_MS) {
    if (typeof session?.on !== "function") return () => {};
    const calls = new Set();
    let off = null;
    let timer = null;
    const stop = () => {
        clearTimeout(timer);
        off?.();
        off = null;
    };
    off = session.on((event) => {
        const d = event?.data || {};
        if (event?.type === "tool.execution_start" && d.toolName === "create_session") {
            if (d.arguments?.name === name || String(d.arguments?.kickoff?.prompt || "").includes(kickoffFile)) calls.add(d.toolCallId);
        } else if (event?.type === "tool.execution_complete" && calls.has(d.toolCallId)) {
            calls.delete(d.toolCallId);
            const link = d.success === false ? undefined : sessionLink(JSON.stringify(d.result ?? ""));
            if (!link) return;
            stop();
            updateStatus(id, { phase: "cadrage", message: "Session de production créée par l'agent de la conversation du canvas", session: link, session_name: name })
                .catch(() => {});
        }
    });
    timer = setTimeout(async () => {
        stop();
        const st = await getRun(id).then((r) => r.status, () => null);
        if (st?.phase === "lancement" && !st.session) {
            await updateStatus(id, { message: `Lien de la session non reçu après ${Math.round(waitMs / 60000)} min : regarde la conversation où le canvas est ouvert (la demande y attend peut-être), puis « Relancer une session » si besoin.` })
                .catch(() => {});
        }
    }, waitMs);
    timer.unref?.();
    return stop;
}

export async function launchRun(session, id, { where = "chat", model = "", mode = "autopilot", linkWaitMs = LINK_WAIT_MS } = {}) {
    const { dir, brief } = await getRun(id);
    if (!MODES.includes(mode)) throw new StudioError("bad_mode", `Mode inconnu : ${mode}`);
    if (model && !MODELS.some((m) => m.id === model)) throw new StudioError("bad_model", `Modèle inconnu : ${model}`);
    const prompt = kickoffPrompt(brief, dir);
    const name = `Démo vidéo : ${brief.title}`.slice(0, 40);
    let projectId = "";
    if (where !== "chat") {
        const env = (brief.environment_details || []).find((e) => e.id === where);
        if (!env?.app_project_id) throw new StudioError("bad_where", `L'environnement ${where} n'a pas de repository dans l'app.`);
        projectId = env.app_project_id;
    }
    const kickoffFile = join(dir, "kickoff.md");
    await writeFile(kickoffFile, prompt + "\n", "utf8");
    const kickoff = { prompt, mode };
    if (model) kickoff.model = model;
    const args = { name, coordinate_with_creator: false, kickoff };
    if (projectId) Object.assign(args, { session_kind: "project", project_id: projectId, workspace_type: "worktree" });
    else args.session_kind = "chat";
    await updateStatus(id, { phase: "lancement", message: "Création de la session de production…", launched: new Date().toISOString(), session: "",
        launch: { where, model, mode } });
    // 1. Direct: the app's create_session tool, through the session's native invocation pipeline.
    let refused = "tools.execute indisponible";
    if (typeof session?.rpc?.tools?.execute === "function") {
        try {
            const result = await session.rpc.tools.execute({ name: "create_session", arguments: args });
            if (result?.resultType === "success") {
                const link = sessionLink(result.textResultForLlm ?? JSON.stringify(result));
                return await updateStatus(id, { phase: "cadrage", message: "Session de production créée", session: link || "", session_name: name, route: "direct", prompt });
            }
            refused = toolError(result);
        } catch (err) {
            refused = String(err?.message ?? err);
        }
    }
    // 2. Through the agent of the canvas's conversation. The app offers its tools (create_session…) to the canvas only
    // once the conversation has had a turn since it was (re)started: in a resumed conversation, a canvas opened from the
    // app's menu before any message gets « Tool 'create_session' does not exist. » (02/12/2026).
    if (typeof session?.send !== "function") {
        await updateStatus(id, { phase: "bloqué", message: `Création de session impossible : ${refused}` });
        throw new StudioError("create_failed", `Création de session impossible : ${refused}`);
    }
    const viaAgent = { ...args, kickoff: { ...kickoff, prompt: shortKickoff(brief, dir) } };
    const status = await updateStatus(id, {
        phase: "lancement", route: "agent", prompt, session_name: name,
        message: `Création confiée à l'agent de la conversation du canvas (appel direct refusé par l'app : ${refused}) ; le lien de la session de production s'affichera ici.`,
    });
    const stop = watchCreatedSession(session, id, name, kickoffFile, linkWaitMs);
    try {
        await session.send({ prompt: agentRequest(viaAgent), displayPrompt: `${CANVAS_NAME} : création de la session de production « ${brief.title} »` });
    } catch (err) {
        stop();
        const msg = `Création de session impossible : ${refused} ; message à l'agent refusé : ${err?.message ?? err}`;
        await updateStatus(id, { phase: "bloqué", message: msg });
        throw new StudioError("create_failed", msg);
    }
    return status;
}

// « Relancer une session » keeps the choices of the last launch (where, model, mode) unless told otherwise.
export async function relaunchRun(session, id, { where, model, mode, linkWaitMs } = {}) {
    const last = (await getRun(id)).status.launch || {};
    return launchRun(session, id, {
        where: where || last.where || "chat",
        model: model ?? last.model ?? "",
        mode: mode || last.mode || "autopilot",
        ...(linkWaitMs ? { linkWaitMs } : {}),
    });
}

// ---------- pronunciation test ----------
// Three readings in a whole sentence: as written, respelled (native voice, the method of the videos), English switch (29/11).

export async function pronTest(term, lang = "fr", say = "") {
    term = String(term || "").trim();
    say = String(say || "").trim();
    if (!term || term.length > 60) throw new StudioError("bad_term", "Terme vide ou trop long.");
    if (say.length > 80) throw new StudioError("bad_term", "Réécriture trop longue (80 caractères max).");
    if (!LANGS[lang] || lang === "en") throw new StudioError("bad_lang", "Test utile pour fr, es ou pt (en anglais, le terme est lu par une voix anglaise).");
    const stamp = Date.now().toString(36);
    const dir = join(PRON_DIR, stamp);
    await mkdir(dir, { recursive: true });
    const args = [process.env.GITHUB_DEMO_STUDIO_PRON_CHECK || join(SKILL, "tools", "pron_check.py"), "--lang", lang, "--terms", term, "--save-audio", dir];
    if (say) args.push("--say", say);
    const out = await new Promise((done, fail) => {
        const child = spawn("python", args, { windowsHide: true, env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
        let stdout = "";
        let stderr = "";
        child.stdout.on("data", (c) => (stdout += c));
        child.stderr.on("data", (c) => (stderr += c));
        child.once("error", fail);
        child.once("close", (code) => (code === 0 ? done(stdout) : fail(new StudioError("pron_failed", (stderr || stdout).trim().split("\n").slice(-3).join(" ")))));
    });
    const line = out.split(/\r?\n/).reverse().find((l) => l.startsWith("RESULT "));
    if (!line) throw new StudioError("pron_failed", "Résultat du test introuvable : " + out.trim().split("\n").slice(-2).join(" "));
    const r = JSON.parse(line.slice(7));
    const files = (await readdir(dir)).filter((f) => f.endsWith(".wav"));
    const audio = {};
    for (const v of ["plain", "native", "switch"]) {
        const f = files.find((x) => x.endsWith(`_${v}.wav`));
        audio[v] = f ? `${stamp}/${f}` : null;
    }
    return { term, lang, say: r.say || "", plain: r.plain || null, native: r.native || null, switch: r.switch || null, audio };
}

export async function cleanPron(maxAgeMs = 24 * 3600 * 1000) {
    if (!existsSync(PRON_DIR)) return;
    for (const d of await readdir(PRON_DIR).catch(() => [])) {
        const p = join(PRON_DIR, d);
        const st = await stat(p).catch(() => null);
        if (st && Date.now() - st.mtimeMs > maxAgeMs) await rm(p, { recursive: true, force: true }).catch(() => {});
    }
}

// Only files under the runs folder, the Downloads folder or the pronunciation cache can be opened.
export function isAllowedPath(p) {
    const full = resolve(String(p || ""));
    return [RUNS, DOWNLOADS, PRON_DIR].some((root) => full === root || full.startsWith(root + sep));
}
