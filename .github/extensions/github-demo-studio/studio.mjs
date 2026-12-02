// Domain logic of the « Studio démos GitHub » canvas: environments, briefs/runs,
// kickoff prompt, launch of a production session, lexicon and pronunciation test.
// Data: ~/.copilot/github-demo-studio (environments.json, runs/<id>/, lexicon.user.json, pron/).
// The production itself is done by the github-demo-video skill in another app session.
import { readFile, writeFile, mkdir, rename, readdir, stat, rm, appendFile } from "node:fs/promises";
import { closeSync, existsSync, openSync } from "node:fs";
import { dirname, isAbsolute, join, resolve, sep } from "node:path";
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
export const SETTINGS_FILE = join(DATA_ROOT, "settings.json");
export const LOGINS = join(DATA_ROOT, "logins");
// Runtime of the skill (tools/setup.ps1), shared by every checkout: Edge profiles used for filming, one per environment.
export const ENGINE_HOME = process.env.GITHUB_DEMO_ENGINE_HOME || join(process.env.LOCALAPPDATA || join(HOME, "AppData", "Local"), "github-demo-studio");
export const PROFILES = join(ENGINE_HOME, "profiles");

// What the agent of a production may do in an environment (Environnements tab). need: minimum GitHub role per scope.
export const ACCESS = [
    { id: "read", label: "Lecture seule", hint: "rien n'est créé ni modifié sur GitHub", need: { repo: "pull", org: "member", enterprise: "member" } },
    { id: "contribute", label: "Contribuer", hint: "issues, branches, pull requests, commentaires ; ni push sur la branche par défaut, ni réglage", need: { repo: "push", org: "member", enterprise: "member" } },
    { id: "maintain", label: "Maintenir", hint: "en plus : fusionner, labels, Projects, workflows ; ni réglage de sécurité, ni ruleset", need: { repo: "maintain", org: "member", enterprise: "member" } },
    { id: "admin", label: "Administrer", hint: "en plus : réglages du repository ou de l'organisation (fonctionnalités, sécurité)", need: { repo: "admin", org: "admin", enterprise: "owner" } },
];
const ROLE_RANK = { repo: ["pull", "triage", "push", "maintain", "admin"], org: ["member", "admin"], enterprise: ["member", "owner"] };
const ROLE_LABEL = { repo: { pull: "Read", triage: "Triage", push: "Write", maintain: "Maintain", admin: "Admin" }, org: { member: "Member", admin: "Owner" },
    enterprise: { member: "Member", owner: "Owner" } };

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

// Environment shipped with the canvas and seeded once: the GitHub Copilot app itself. Repositories, organizations and
// enterprises are added by each user in the Environnements tab, with their own GitHub accounts.
const DEFAULT_ENVIRONMENTS = [
    {
        id: "copilot-app",
        label: "GitHub Copilot app (ce PC)",
        kind: "app",
        host: "",
        url: "",
        extra_urls: [],
        account: "",
        gh_env: "",
        content: "L'app de bureau elle-même : conversations, sessions d'agents, canvas, vues My work (pull requests, issues) des repositories configurés.",
        permissions: "Pilotée seulement par ses outils natifs (navigate_to, navigate_to_my_work, navigate_to_github_item, open_canvas, create_session, send_session_message…) depuis une conversation de scène, un Project ou la conversation de production. Computer Use refuse l'app : ni clic ni observation de l'app, prise automatique non regardée par l'agent (à valider par l'utilisateur). Lecture seule sur GitHub sauf environnement qui l'autorise.",
        access: "read",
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
    "local_path", "edge_profile", "app_id", "window_title", "observe", "drive", "recorder", "access", "can_create", "can_bypass", "can_delete", "default"];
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

// Adds or updates an environment. On update, only the fields given change (an agent can send { id, access } alone); the
// last access check is dropped when the host, URL or account changes.
export async function saveEnvironment(input) {
    const id = String(input?.id || "").trim().toLowerCase();
    if (!/^[a-z0-9][a-z0-9-]{0,39}$/.test(id)) throw new StudioError("bad_env_id", "Identifiant : lettres minuscules, chiffres et tirets (40 max).");
    const list = await loadEnvironments();
    const i = list.findIndex((e) => e.id === id);
    const prev = i >= 0 ? list[i] : null;
    const env = { ...(prev || {}) };
    for (const k of ENV_FIELDS) if (input[k] !== undefined) env[k] = input[k];
    env.id = id;
    if (!String(env.label || "").trim()) throw new StudioError("bad_env", "Le nom de l'environnement est obligatoire.");
    env.extra_urls = Array.isArray(env.extra_urls) ? env.extra_urls.map(String).filter(Boolean)
        : String(env.extra_urls || "").split(/\s+/).filter(Boolean);
    env.default = env.default === true || env.default === "true";
    for (const k of ["label", "kind", "host", "url", "account", "gh_env", "content", "permissions", "app_project_id", "local_path", "edge_profile",
        "app_id", "window_title", "observe", "drive", "recorder"]) {
        env[k] = String(env[k] ?? "").trim();
    }
    env.kind ||= "repository";
    env.edge_profile ||= env.id;
    env.access = ACCESS.some((a) => a.id === env.access) ? env.access : "";
    for (const k of ["can_create", "can_bypass", "can_delete"]) env[k] = env[k] === true || env[k] === "true";
    if (env.kind === "app") {
        if (!env.window_title) throw new StudioError("bad_env", "App de bureau : indique le titre de la fenêtre à enregistrer (ex. GitHub Copilot).");
        env.recorder ||= "window_rec";
        env.observe = env.observe === "open" ? "open" : "blind";
        if (BLOCKED_APPS.includes(env.app_id)) env.observe = "blind";
        env.drive = env.drive === "computer-use" && env.observe === "open" ? "computer-use" : "native-tools";
    } else {
        for (const k of ["app_id", "window_title", "observe", "drive", "recorder"]) delete env[k];
    }
    if (prev && ["host", "url", "account", "gh_env"].some((k) => String(prev[k] ?? "") !== String(env[k] ?? ""))) delete env.check;
    if (i >= 0) list[i] = env;
    else list.push(env);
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

// ---------- settings (Réglages tab) ----------

export const REPORT_LANGS = { fr: "français", en: "anglais" };
const SETTINGS_DEFAULT = { name: "", report_language: "fr", delivery_dir: "", speech_endpoint: "" };
let settings = { ...SETTINGS_DEFAULT };

export const currentSettings = () => settings;

export async function loadSettings() {
    const saved = await readJson(SETTINGS_FILE, {});
    settings = Object.fromEntries(Object.entries(SETTINGS_DEFAULT).map(([k, v]) => [k, typeof saved?.[k] === "string" ? saved[k] : v]));
    if (!REPORT_LANGS[settings.report_language]) settings.report_language = "fr";
    return settings;
}

export async function saveSettings(input = {}) {
    const next = { ...(await loadSettings()) };
    if (input.name !== undefined) {
        next.name = String(input.name).trim();
        if (next.name.length > 40) throw new StudioError("bad_settings", "Prénom : 40 caractères au plus.");
    }
    if (input.report_language !== undefined) {
        if (!REPORT_LANGS[input.report_language]) throw new StudioError("bad_settings", "Langue des comptes rendus : fr ou en.");
        next.report_language = input.report_language;
    }
    if (input.delivery_dir !== undefined) {
        const d = String(input.delivery_dir).trim();
        if (d && !isAbsolute(d)) throw new StudioError("bad_settings", "Dossier de livraison : chemin complet (ex. D:\\Démos), ou vide pour Téléchargements.");
        next.delivery_dir = d ? resolve(d) : "";
    }
    if (input.speech_endpoint !== undefined) next.speech_endpoint = normalizeEndpoint(input.speech_endpoint);
    await writeJson(SETTINGS_FILE, next);
    settings = next;
    return next;
}

// Azure Speech with a Microsoft Entra ID token (az login), as tools/tts.py: only the resource's custom domain accepts it.
export function normalizeEndpoint(value) {
    const v = String(value ?? "").trim().replace(/\/+$/, "");
    if (!v) return "";
    let u = null;
    try {
        u = new URL(v);
    } catch {
        u = null;
    }
    if (!u || u.protocol !== "https:" || u.search || u.hash || u.pathname !== "/" || !/^[a-z0-9][a-z0-9-]*\.cognitiveservices\.azure\.com$/i.test(u.hostname)) {
        throw new StudioError("bad_settings", "Endpoint Azure Speech attendu : https://<ressource>.cognitiveservices.azure.com (domaine personnalisé de la ressource ; authentification par az login).");
    }
    return `https://${u.hostname.toLowerCase()}`;
}

// AZURE_SPEECH_ENDPOINT wins over the settings, as in tools/tts.py.
export const speechEndpoint = () => String(process.env.AZURE_SPEECH_ENDPOINT || settings.speech_endpoint || "").replace(/\/+$/, "");
export const deliveryRoot = () => settings.delivery_dir || DOWNLOADS;
export const outputDir = (id) => join(deliveryRoot(), today(), id);
const who = () => settings.name || "l'utilisateur";
const Who = () => who()[0].toUpperCase() + who().slice(1);

// ---------- processes ----------

function run(cmd, args = [], { env, shell = false, timeout = 20000 } = {}) {
    return new Promise((done) => {
        let out = "";
        let err = "";
        let child;
        try {
            child = spawn(cmd, args, { env, shell, windowsHide: true });
        } catch (e) {
            done({ code: -1, out, err: String(e?.message || e) });
            return;
        }
        const timer = setTimeout(() => child.kill(), timeout);
        child.stdout?.on("data", (c) => (out += c));
        child.stderr?.on("data", (c) => (err += c));
        child.once("error", (e) => {
            clearTimeout(timer);
            done({ code: -1, out, err: String(e?.message || e) });
        });
        child.once("close", (code) => {
            clearTimeout(timer);
            done({ code: code ?? -1, out: out.trim(), err: err.trim() });
        });
    });
}

const firstLine = (s) => String(s || "").split(/\r?\n/).map((l) => l.trim()).find((l) => /error/i.test(l))?.slice(0, 240)
    || String(s || "").split(/\r?\n/).map((l) => l.trim()).find(Boolean)?.slice(0, 240) || "";
const parseJson = (s) => {
    try {
        return JSON.parse(s);
    } catch {
        return null;
    }
};
// Tests: GITHUB_DEMO_STUDIO_GH is a Node script that stands in for gh.
const gh = (args, env) => (process.env.GITHUB_DEMO_STUDIO_GH ? run(process.execPath, [process.env.GITHUB_DEMO_STUDIO_GH, ...args], { env }) : run("gh", args, { env }));

// ---------- GitHub accounts and access checks ----------
// The app gives its GitHub accounts to extension processes as it does to agents: GH_TOKEN (default account) and
// COPILOT_GH_ACCOUNT_<host>_<login> for each account, characters other than a-z and 0-9 written _XX_ in hexadecimal (seen
// on 02/12/2026). The canvas shows only their names; a token only goes into the environment of a gh process.

const encodePart = (s) => String(s).toLowerCase().replace(/[^a-z0-9]/g, (c) => `_${c.charCodeAt(0).toString(16).toUpperCase().padStart(2, "0")}_`);
export const accountVar = (host, login) => `COPILOT_GH_ACCOUNT_${encodePart(host)}_${encodePart(login)}`;

export function decodeAccountVar(name) {
    const s = String(name).replace(/^COPILOT_GH_ACCOUNT_/, "");
    const parts = { host: "", login: "" };
    let key = "host";
    for (let i = 0; i < s.length;) {
        const m = /^_([0-9A-F]{2})_/.exec(s.slice(i));
        if (m) {
            parts[key] += String.fromCharCode(parseInt(m[1], 16));
            i += 4;
        } else if (s[i] === "_" && key === "host") {
            key = "login";
            i += 1;
        } else {
            parts[key] += s[i];
            i += 1;
        }
    }
    return parts.host && parts.login ? parts : null;
}

export function appAccounts(env = process.env) {
    return Object.keys(env).filter((k) => k.startsWith("COPILOT_GH_ACCOUNT_") && env[k])
        .map((k) => ({ ...decodeAccountVar(k), default: !!env.GH_TOKEN && env[k] === env.GH_TOKEN }))
        .filter((a) => a.host)
        .sort((a, b) => Number(b.default) - Number(a.default) || a.host.localeCompare(b.host) || a.login.localeCompare(b.login));
}

// Credentials tried for an environment, in order: its account in the app, the token of its gh prefix, the default account
// of the app (same host), then gh's own sign-in on this PC (gh auth login).
export function ghCandidates(e, env = process.env) {
    const host = String(e.host || "github.com").toLowerCase();
    const login = String(e.account || "").trim();
    const out = [];
    const add = (token, via) => {
        if (token && !out.some((c) => c.token === token)) out.push({ token, via });
    };
    if (login) add(env[accountVar(host, login)], `compte ${login} de l'app`);
    const prefixVar = /GH_TOKEN=\$\{?(\w+)\}?/.exec(e.gh_env || "")?.[1];
    if (prefixVar) add(env[prefixVar], "préfixe gh de l'environnement");
    if (String(env.GH_HOST || "github.com").toLowerCase() === host) add(env.GH_TOKEN, "compte par défaut de l'app");
    out.push({ token: "", via: "connexion gh de ce PC (gh auth login)" });
    return out;
}

// GH_TOKEN also applies to *.ghe.com hosts: it is always set to the chosen token, or removed for gh's own sign-in.
function ghEnv(host, token) {
    const env = { ...process.env, GH_HOST: host, GH_PROMPT_DISABLED: "1", NO_COLOR: "1", GH_NO_UPDATE_NOTIFIER: "1" };
    for (const k of Object.keys(env)) {
        if (["GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN"].includes(k) || k.startsWith("COPILOT_GH_ACCOUNT_")) delete env[k];
    }
    if (token) Object.assign(env, { GH_TOKEN: token, GH_ENTERPRISE_TOKEN: token });
    return env;
}

// What the URL of an environment designates: a repository, an organization or an enterprise.
export function envTarget(e) {
    let u;
    try {
        u = new URL(String(e.url || ""));
    } catch {
        return null;
    }
    const host = u.hostname.toLowerCase();
    const p = u.pathname.split("/").filter(Boolean).map((x) => decodeURIComponent(x));
    if (p[0] === "enterprises" && p[1]) return { scope: "enterprise", host, slug: p[1] };
    if (p[0] === "orgs" && p[1]) return { scope: "org", host, org: p[1] };
    if (p.length === 1) return { scope: "org", host, org: p[0] };
    if (p.length >= 2 && !["users", "settings", "marketplace", "features"].includes(p[0])) return { scope: "repo", host, owner: p[0], repo: p[1].replace(/\.git$/, "") };
    return null;
}

export const levelLabel = (scope, level) => ROLE_LABEL[scope]?.[level] || level || "";

function accessWarnings(e, check) {
    const out = [];
    if (check.role_unreadable) out.push(check.detail);
    if (e.account && check.login && check.login.toLowerCase() !== String(e.account).toLowerCase()) {
        out.push(`connecté en tant que ${check.login}, l'environnement indique ${e.account}`);
    }
    const a = ACCESS.find((x) => x.id === e.access);
    const ranks = ROLE_RANK[check.scope];
    if (a && ranks && check.level && ranks.indexOf(check.level) < ranks.indexOf(a.need[check.scope])) {
        out.push(`droits déclarés « ${a.label} », rôle réel ${levelLabel(check.scope, check.level)} : la session de production ne pourra pas tout faire`);
    }
    return out.join(" ; ");
}

// « Vérifier l'accès »: who answers for this environment with the account the production session will use, and with
// which role. Read-only API calls (user, repository permissions, organization membership, enterprise).
export async function checkEnvironment(id) {
    const e = (await loadEnvironments()).find((x) => x.id === id);
    if (!e) throw new StudioError("unknown_env", `Environnement inconnu : ${id}`);
    if (isApp(e)) throw new StudioError("not_github", "App de bureau : pas d'accès GitHub à vérifier.");
    const target = envTarget(e);
    const host = String(target?.host || e.host || "github.com").toLowerCase();
    const check = { at: new Date().toISOString(), host, ok: false, via: "", login: "", scope: target?.scope || "", level: "", level_label: "", detail: "", warning: "" };
    const tried = [];
    let token = "";
    for (const c of ghCandidates({ ...e, host })) {
        const r = await gh(["api", "--hostname", host, "user", "--jq", ".login"], ghEnv(host, c.token));
        if (r.code === 0 && r.out) {
            token = c.token;
            check.via = c.via;
            check.login = r.out.split(/\s+/)[0];
            break;
        }
        tried.push(`${c.via} : ${firstLine(r.err || r.out) || `code ${r.code}`}`);
    }
    if (!check.login) {
        check.detail = `Aucun compte ne répond pour ${host} (${tried.join(" ; ")}). Ajoute le compte dans la GitHub Copilot app, ou lance gh auth login --hostname ${host}.`;
    } else if (!target) {
        check.ok = true;
        check.detail = "Compte vérifié ; l'URL ne désigne ni repository, ni organisation, ni enterprise.";
    } else {
        const env = ghEnv(host, token);
        if (target.scope === "repo") {
            const r = await gh(["api", "--hostname", host, `repos/${target.owner}/${target.repo}`, "--jq", ".permissions"], env);
            const p = r.code === 0 ? parseJson(r.out) : null;
            check.level = p ? ["admin", "maintain", "push", "triage", "pull"].find((k) => p[k]) || "" : "";
            if (!check.level) check.detail = `Repository ${target.owner}/${target.repo} : ${firstLine(r.err || r.out) || "aucun droit"}`;
        } else if (target.scope === "org") {
            const r = await gh(["api", "--hostname", host, `user/memberships/orgs/${target.org}`], env);
            const m = r.code === 0 ? parseJson(r.out) : null;
            check.level = m?.state === "active" ? (m.role === "admin" ? "admin" : "member") : "";
            if (!check.level) check.detail = `Organisation ${target.org} : ${m?.state ? `invitation ${m.state}` : firstLine(r.err || r.out) || "pas membre"}`;
        } else {
            const r = await gh(["api", "--hostname", host, "graphql", "-f", "query=query($slug: String!) { enterprise(slug: $slug) { slug viewerIsAdmin } }",
                "-f", `slug=${target.slug}`], env);
            const j = parseJson(r.out);
            const ent = j?.data?.enterprise;
            const why = firstLine(j?.errors?.[0]?.message || r.err || r.out);
            check.level = ent ? (ent.viewerIsAdmin ? "owner" : "member") : "";
            if (!ent && /read:enterprise/i.test(why)) {
                // The tokens of the app have no read:enterprise scope (seen on 03/12/2026): the account works, its role in the
                // enterprise cannot be read. On a GHE.com tenant, every organization belongs to the enterprise: the ones the
                // account sees say what the production can reach. On github.com they would mix every organization of the account.
                check.role_unreadable = true;
                check.detail = `rôle dans l'enterprise ${target.slug} non lisible avec ce compte (jeton sans le scope read:enterprise)`;
                if (host !== "github.com") {
                    const o = await gh(["api", "--hostname", host, "user/orgs", "--jq", "[.[].login]"], env);
                    const orgs = o.code === 0 ? parseJson(o.out) || [] : null;
                    check.detail += orgs ? ` ; organisations visibles par ce compte : ${orgs.length ? orgs.slice(0, 10).join(", ") : "aucune"}` : "";
                }
            } else if (!check.level) {
                check.detail = `Enterprise ${target.slug} : ${why || "introuvable ou non visible avec ce compte"}`;
            }
        }
        check.ok = !!check.level || !!check.role_unreadable;
        check.level_label = levelLabel(check.scope, check.level);
    }
    check.warning = check.ok ? accessWarnings(e, check) : "";
    const list = await loadEnvironments();
    const i = list.findIndex((x) => x.id === id);
    if (i >= 0) {
        list[i].check = check;
        await writeJson(ENV_FILE, list);
    }
    return check;
}

// ---------- filming profiles (Edge, one per environment) ----------

export const profileDir = (e) => join(PROFILES, e.edge_profile || e.id);
const loginLog = (e) => join(LOGINS, `${e.id}.log`);
const loginScript = () => process.env.GITHUB_DEMO_STUDIO_LOGIN_SCRIPT || join(SKILL, "capture", "login.mjs");
function profileUrl(e) {
    try {
        return `${new URL(e.url).origin}/`;
    } catch {
        return `https://${e.host || "github.com"}/`;
    }
}

// State of the filming profile, from the last line written by capture/login.mjs for this environment.
export async function profileStatus(e) {
    if (!e || isApp(e)) return null;
    const text = await readFile(loginLog(e), "utf8").catch(() => "");
    const line = text.trim().split(/\r?\n/).filter(Boolean).at(-1);
    if (!line) return null;
    const at = line.split(" ")[0];
    let m;
    if ((m = /SIGNED IN as (\S+)/.exec(line))) return { state: "signed_in", login: m[1], at };
    if (/NOT SIGNED IN/.test(line)) return { state: "signed_out", at };
    if (/TIMEOUT/.test(line)) return { state: "timeout", at };
    if ((m = /ERROR (.*)$/.exec(line))) return { state: "error", detail: m[1].slice(0, 240), at };
    if (/login page open/.test(line)) return { state: "waiting", at };
    return { state: "unknown", detail: line.slice(0, 240), at };
}

// Edge keeps <profile>\lockfile open while it uses the profile (a production may be filming with it): never open it then.
export function profileInUse(dir) {
    const lock = join(dir, "lockfile");
    if (!existsSync(lock)) return false;
    try {
        closeSync(openSync(lock, "r+"));
        return false;
    } catch (e) {
        return ["EBUSY", "EPERM", "EACCES"].includes(e?.code);
    }
}

// « Connecter le profil »: a visible Edge window on the environment's sign-in page, in its filming profile; the user signs
// in himself (password, SSO, MFA), the script only waits for the GitHub session. check=true: headless, no window.
export async function profileLogin(id, { check = false } = {}) {
    const e = (await loadEnvironments()).find((x) => x.id === id);
    if (!e) throw new StudioError("unknown_env", `Environnement inconnu : ${id}`);
    if (isApp(e)) throw new StudioError("not_github", "App de bureau : pas de profil Edge à connecter.");
    const script = loginScript();
    if (!existsSync(script)) throw new StudioError("no_skill", `Script de connexion introuvable : ${script}`);
    if (!process.env.GITHUB_DEMO_STUDIO_LOGIN_SCRIPT && !existsSync(join(ENGINE_HOME, "capture", "node_modules", "playwright"))
        && !existsSync(join(dirname(script), "node_modules", "playwright"))) {
        throw new StudioError("no_runtime", "Runtime de tournage absent (Playwright) : lance skills\\github-demo-video\\tools\\setup.ps1 (onglet Réglages, prérequis).");
    }
    if (profileInUse(profileDir(e))) {
        throw new StudioError("profile_busy", `Le profil de tournage « ${e.edge_profile || e.id} » est ouvert dans Edge (une production filme peut-être avec) : réessaie plus tard.`);
    }
    await mkdir(LOGINS, { recursive: true });
    const args = [script, ...(check ? ["--check"] : []), profileDir(e), profileUrl(e), loginLog(e)];
    if (check) {
        const r = await run("node", args, { timeout: 120000 });
        const st = await profileStatus(e);
        if (r.code !== 0 && !["signed_in", "signed_out"].includes(st?.state)) {
            throw new StudioError("profile_check_failed", firstLine(r.err || r.out) || `Vérification du profil impossible (code ${r.code}).`);
        }
        return st;
    }
    await appendFile(loginLog(e), `${new Date().toISOString()} login page opening (Studio canvas)\n`, "utf8");
    const child = spawn("node", args, { detached: true, stdio: "ignore", windowsHide: false });
    await new Promise((done, fail) => {
        child.once("error", fail);
        child.once("spawn", done);
    });
    child.unref();
    return { state: "waiting", at: new Date().toISOString() };
}

// ---------- voice and prerequisites ----------

function speechToken() {
    if (process.env.GITHUB_DEMO_STUDIO_SPEECH_TOKEN) return Promise.resolve(process.env.GITHUB_DEMO_STUDIO_SPEECH_TOKEN); // tests only
    return run("az account get-access-token --scope https://cognitiveservices.azure.com/.default --query accessToken -o tsv", [], { shell: true, timeout: 60000 })
        .then((r) => {
            if (r.code === 0 && r.out) return r.out;
            throw new StudioError("no_az", `Jeton Azure indisponible : installe Azure CLI et lance az login. ${firstLine(r.err)}`.trim());
        });
}

// « Tester la voix »: one sentence synthesized by the configured endpoint, with the token of az login.
export async function speechCheck(endpoint) {
    const ep = process.env.AZURE_SPEECH_ENDPOINT || !endpoint ? speechEndpoint() : normalizeEndpoint(endpoint);
    if (!ep) throw new StudioError("no_speech", "Aucun endpoint Azure Speech : renseigne-le dans Réglages, ou choisis « Sans voice-over » dans tes briefs.");
    const voice = (await loadLexicon()).voices.fr?.voice || "fr-FR-DeniseNeural";
    const started = Date.now();
    const token = await speechToken();
    const ssml = `<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="fr-FR"><voice name="${voice}">Test de la voix du Studio démos GitHub.</voice></speak>`;
    let r;
    try {
        r = await fetch(`${ep}/tts/cognitiveservices/v1`, {
            method: "POST",
            headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/ssml+xml; charset=utf-8", "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm",
                "User-Agent": "github-demo-studio" },
            body: ssml,
            signal: AbortSignal.timeout(30000),
        });
    } catch (e) {
        throw new StudioError("speech_failed", `Azure Speech injoignable (${ep}) : ${e?.message || e}`);
    }
    if (!r.ok) {
        const why = r.status === 401 || r.status === 403
            ? " : ce compte az n'a pas accès à la ressource (rôle Cognitive Services Speech User), ou ce n'est pas son domaine personnalisé"
            : "";
        throw new StudioError("speech_failed", `Azure Speech a répondu ${r.status}${why}.`);
    }
    const audio = Buffer.from(await r.arrayBuffer());
    const stamp = Date.now().toString(36);
    await mkdir(join(PRON_DIR, stamp), { recursive: true });
    await writeFile(join(PRON_DIR, stamp, "voice_check.wav"), audio);
    return { ok: true, endpoint: ep, voice, bytes: audio.length, ms: Date.now() - started, audio: `${stamp}/voice_check.wav` };
}

const EDGE_PATHS = [
    join(process.env["ProgramFiles(x86)"] || "C:\\Program Files (x86)", "Microsoft", "Edge", "Application", "msedge.exe"),
    join(process.env.ProgramFiles || "C:\\Program Files", "Microsoft", "Edge", "Application", "msedge.exe"),
];

// « Prérequis de ce PC » (Réglages tab): what a production needs, read-only.
export async function doctor() {
    const major = (s) => Number((String(s).match(/(\d+)\.\d+/) || [])[1] || 0);
    const [node, python, git, ghv, az] = await Promise.all([
        run("node", ["--version"]), run("python", ["--version"]), run("git", ["--version"]), gh(["--version"], process.env),
        run("az account show --query user.name -o tsv", [], { shell: true, timeout: 40000 }),
    ]);
    const edge = EDGE_PATHS.find((p) => existsSync(p));
    const accounts = appAccounts();
    const items = [
        { id: "node", label: "Node.js 20 ou plus", ok: node.code === 0 && major(node.out) >= 20, detail: node.code === 0 ? node.out : "introuvable dans le PATH",
            need: "tournage et montage" },
        { id: "python", label: "Python 3", ok: python.code === 0 && /Python 3\./.test(python.out + python.err), detail: firstLine(python.out || python.err) || "introuvable dans le PATH",
            need: "outils de la skill" },
        { id: "git", label: "Git", ok: git.code === 0, detail: firstLine(git.out) || "introuvable dans le PATH", need: "installation et mises à jour" },
        { id: "gh", label: "GitHub CLI (gh)", ok: ghv.code === 0, detail: firstLine(ghv.out) || "introuvable dans le PATH", need: "actions réelles, vérification des accès" },
        { id: "edge", label: "Microsoft Edge", ok: !!edge, detail: edge || "introuvable", need: "tournage" },
        { id: "playwright", label: "Runtime de tournage (Playwright)", ok: existsSync(join(ENGINE_HOME, "capture", "node_modules", "playwright")),
            detail: join(ENGINE_HOME, "capture"), need: "tournage ; installé par tools/setup.ps1" },
        { id: "remotion", label: "Runtime de montage (Remotion)", ok: existsSync(join(ENGINE_HOME, "engine", "node_modules", "remotion")),
            detail: join(ENGINE_HOME, "engine"), need: "montage ; installé par tools/setup.ps1" },
        { id: "skill", label: "Skill github-demo-video installée", ok: existsSync(join(INSTALLED_SKILL, "SKILL.md")), detail: INSTALLED_SKILL,
            need: "productions ; install.ps1" },
        { id: "accounts", label: "Comptes GitHub de l'app", ok: accounts.length > 0,
            detail: accounts.map((a) => `${a.login} (${a.host})${a.default ? ", par défaut" : ""}`).join(" ; ") || "aucun compte vu par le canvas", need: "actions réelles" },
        { id: "az", label: "Azure CLI connecté (az login)", ok: az.code === 0 && !!az.out, detail: az.code === 0 && az.out ? firstLine(az.out) : firstLine(az.err) || "introuvable ou non connecté",
            need: "voice-over seulement" },
        { id: "speech", label: "Endpoint Azure Speech", ok: !!speechEndpoint(), detail: speechEndpoint() || "à renseigner ci-dessus", need: "voice-over seulement" },
    ];
    return { at: new Date().toISOString(), items };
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

// Optional fields read by coherence.py init (references/coherence.md): a list (texts, or objects such as {name, url} or
// {ref, public, use}) or a text with one item per line.
function briefList(value) {
    const items = Array.isArray(value) ? value : String(value ?? "").split(/\r?\n/);
    return items.map((x) => (typeof x === "string" ? x.trim().slice(0, 300) : x && typeof x === "object" ? x : null)).filter(Boolean).slice(0, 20);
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
        environment_details: await Promise.all(ids.map(async (id) => {
            const e = envs.find((x) => x.id === id);
            return { ...e, profile: await profileStatus(e) };
        })),
        notes: String(input.notes || "").trim(),
    };
    const key = String(input.key_message || "").trim();
    if (key.length > 300) throw new StudioError("bad_brief", "Message clé : 300 caractères au plus.");
    if (key) brief.key_message = key;
    for (const k of ["features", "proofs", "narrative_sources"]) {
        const list = briefList(input[k]);
        if (list.length) brief[k] = list;
    }
    if (brief.environment_details.some(isApp)) brief.desktop_consent = input.desktop_consent === true || input.desktop_consent === "true";
    if (languages.includes("pt") && input.pt_locale === "pt-PT") brief.locales = { pt: "pt-PT" };
    return brief;
}

export async function saveBrief(input, { runId } = {}) {
    await loadSettings();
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
    brief.output_dir = previous.output_dir || outputDir(id);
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

// force: a production whose session stopped without saying so (phase still « cadrage »…). A session that still writes
// in it then gets an error from status.py (no project folder).
export async function archiveRun(id, { force = false } = {}) {
    const { dir, status } = await getRun(id);
    if (!force && status.phase && !ARCHIVABLE.includes(status.phase)) {
        throw new StudioError("run_active", `Production en cours (phase « ${status.phase} ») : retire-la une fois terminée ou bloquée, ou force le retrait.`);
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

// Rights of an environment as told to the production session. Without a declared level (environment written before
// 03/12/2026), the free text is given as it is, without inventing permissions.
function accessText(e) {
    const a = ACCESS.find((x) => x.id === e.access);
    if (!a || isApp(e)) return e.permissions || "non précisés";
    const flags = [e.can_create ? "création autorisée" : "pas de création", e.can_bypass ? "contournement des rulesets autorisé" : "pas de contournement des rulesets",
        e.can_delete ? "suppression de ce qu'il a créé autorisée" : "aucune suppression"];
    return `${a.label} (${a.hint}) ; ${flags.join(", ")}${e.permissions ? ` ; précisions : ${e.permissions}` : ""}`;
}

function checkText(e) {
    const c = e.check;
    if (!c) return "accès non vérifié depuis le canvas";
    const day = String(c.at || "").slice(0, 10);
    if (!c.ok) return `accès refusé au contrôle du ${day} : ${c.detail}`;
    return `accès vérifié le ${day} : ${c.login} (${c.via})${c.level_label ? `, rôle ${c.level_label}` : ""}${c.warning ? ` ; attention : ${c.warning}` : ""}`;
}

export const PROFILE_STATES = { signed_in: "connecté", signed_out: "non connecté", waiting: "connexion en cours", timeout: "connexion non faite (délai dépassé)",
    error: "erreur", unknown: "état inconnu" };
function profileText(e) {
    const p = e.profile;
    const name = e.edge_profile || e.id;
    if (!p) return `profil Edge de tournage « ${name} » non vérifié`;
    return `profil Edge de tournage « ${name} » : ${PROFILE_STATES[p.state] || p.state}${p.login ? ` (${p.login}, ${String(p.at || "").slice(0, 10)})` : ""}`;
}

const listText = (v) => (Array.isArray(v) ? v : []).map((x) => (typeof x === "string" ? x : x?.name || x?.ref || JSON.stringify(x))).join(" ; ");

// Environment details of a saved brief, refreshed at launch: rights, access check and filming profile of today.
async function freshDetails(brief) {
    const envs = await loadEnvironments();
    const details = await Promise.all((brief.environments || []).map(async (id) => {
        const e = envs.find((x) => x.id === id) || (brief.environment_details || []).find((x) => x?.id === id);
        return e ? { ...e, profile: await profileStatus(e) } : null;
    }));
    return { ...brief, environment_details: details.filter(Boolean) };
}

export function kickoffPrompt(brief, dir) {
    const tools = join(PRODUCTION_SKILL, "tools");
    const envLines = (brief.environment_details || []).map((e) => isApp(e)
        ? `  - ${e.id} : ${e.label} | app de bureau, fenêtre « ${e.window_title || "?"} », ${e.observe === "open" ? "observable par Computer Use" : "prise aveugle (Computer Use refuse l'app)"}`
          + `, pilotage ${e.drive || "native-tools"}, enregistrement ${e.recorder || "window_rec"} | contenu : ${e.content || "?"} | droits : ${e.permissions || "?"}`
        : `  - ${e.id} : ${e.label} | ${e.url}${e.extra_urls?.length ? " + " + e.extra_urls.join(" ") : ""} | compte ${e.account || "par défaut de l'app"}`
          + `${e.gh_env ? ` (gh : ${e.gh_env})` : ""} | contenu : ${e.content || "?"} | droits : ${accessText(e)} | ${checkText(e)} | ${profileText(e)}`
          + `${e.app_project_id ? ` | repository dans l'app : ${e.app_project_id}` : ""}`);
    const apps = (brief.environment_details || []).filter(isApp);
    const windows = apps.map((e) => `« ${e.window_title} »`).join(", ");
    const desktopLines = apps.length ? [
        `- Séquences hors navigateur (${apps.map((e) => e.label).join(", ")}) : prise automatique de references/hors-navigateur.md, sans personne dans la boucle. window_rec (capture/window_rec.mjs, Edge dédié) enregistre la seule fenêtre ${windows}, sans son (tools/desktop_take.py recwait, puis stop) ; une conversation de scène, un Project (send_session_message) ou ta propre conversation pilote l'app avec ses outils (navigate_to_my_work, navigate_to_github_item, open_canvas…) ; tools/desktop_take.py cut monte la prise d'après les journaux. Le PC doit rester déverrouillé pendant la prise.`,
        `- Computer Use refuse la GitHub Copilot app : ne l'actionne et ne l'observe jamais, ni par Computer Use ni autrement, et ne regarde pas ses enregistrements (ni planche, ni frame, ni still, ni OCR) ; la vidéo finit « à valider » par ${who()}.`,
        `- Les sessions lancées pendant une prise ont des effets réels (pull requests, automations, questions en attente) : seulement là où l'environnement l'autorise ; ne fusionne rien, ne réponds pas à leurs questions à la place de ${who()}, et liste ces effets dans le compte rendu.`,
        brief.desktop_consent
            ? `- Autorisation de ${who()} pour cette production : tu peux enregistrer automatiquement la seule fenêtre ${windows} avec window_rec, sans son.`
            : `- ${Who()} n'a pas autorisé l'enregistrement automatique dans le brief : demande son accord avant de lancer window_rec ; en son absence, tournage à deux ou statut « à filmer ».`,
    ] : [
        "- Séquences dans la GitHub Copilot app : l'environnement copilot-app n'est pas dans le brief ; si le scénario en a besoin, signale-le (prise automatique : references/hors-navigateur.md) ou prépare un tournage à deux (statut « à filmer »).",
    ];
    const langs = brief.languages.map((l) => `${l} (${brief.voices?.[l] || "voix par défaut"}${l === "pt" && brief.locales?.pt ? `, ${brief.locales.pt}` : ""})`).join(", ");
    const voice = brief.voiceover === "without" ? null : speechEndpoint()
        ? `- Voix : Azure Speech ${speechEndpoint()} (réglages du Studio, lus aussi par tts.py).`
        : `- Voix : aucun endpoint Azure Speech dans les réglages du Studio : demande-le à ${who()} avant la narration, ou propose la version sans voice-over.`;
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
        brief.key_message ? `- Message clé : ${brief.key_message}` : null,
        brief.features?.length ? `- Features GitHub à montrer : ${listText(brief.features)}` : null,
        brief.proofs?.length ? `- Preuves attendues à l'écran : ${listText(brief.proofs)}` : null,
        brief.narrative_sources?.length ? `- Sources de discours (à lire au cadrage ; jamais citées ni copiées dans la vidéo) : ${listText(brief.narrative_sources)}` : null,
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
        `- Suis le déroulé de la skill et mets l'avancement à jour à chaque étape : python "${join(tools, "status.py")}" "${dir}" --phase <phase> --message "..." [--progress 0.5] (le canvas Studio démos GitHub l'affiche ; un message qui commence par « Action requise : » signale à ${who()} qu'il doit agir).`,
        "- Cohérence : fiche coherence.json au cadrage, avant toute action réelle (coherence.py init, lint --stage plan, table --write ; en mode plan elle fait partie du plan) ; écarts et actions fortes déclarés avant d'agir ; après le montage, frames puis verdict (references/coherence.md).",
        "- Termes techniques écrits en anglais (lexique de la skill) : lexicon.py lint à 0 issue avant la voix. À l'oral, en fr/es/pt, la voix garde son accent natif (pas de bascule en anglais) ; nouveaux termes : pron_tune.py --project --out puis pron_context.py --project --tune --apply user, avant la synthèse.",
        `- Droits : dans chaque environnement, fais seulement ce que ses droits autorisent (création, contournement des rulesets, suppression), avec le compte indiqué pour gh. Au-delà, demande à ${who()}, ou mets la séquence en scène et déclare-la dans la fiche de cohérence.`,
        "- Aucune UI interne à l'écran ; tout chiffre doit être réel et sourcé.",
        voice,
        ...desktopLines,
        `- Compte rendu final en ${REPORT_LANGS[settings.report_language] || "français"} : vidéos et durées, réel / mis en scène, séquences à valider, limites, liens.`,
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
    const { dir, brief: saved } = await getRun(id);
    await loadSettings();
    const brief = await freshDetails(saved);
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
    return [RUNS, DOWNLOADS, deliveryRoot(), PRON_DIR].some((root) => full === root || full.startsWith(root + sep));
}
