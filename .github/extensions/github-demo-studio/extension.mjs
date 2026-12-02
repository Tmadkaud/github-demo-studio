// Extension: github-demo-studio
// Canvas « Studio démos GitHub » : écrire le brief d'une démo vidéo (scénario, langues fr/en/es/pt, avec ou sans
// slides, avec ou sans voice-over, palier de durée, environnements présélectionnés), lancer la production dans une
// nouvelle session de la GitHub Copilot app (skill github-demo-video), suivre les productions, gérer les
// environnements et le lexique technique (termes écrits en anglais, lus par la voix de la langue avec une réécriture
// mesurée ; test de prononciation à écouter).
// Données : ~/.copilot/github-demo-studio (environments.json, runs/<id>/, lexicon.user.json, pron/).
// Rien n'est envoyé hors du poste, sauf le test de prononciation (Azure Speech, compte az de l'utilisateur).
import { createServer } from "node:http";
import { readFile, mkdir, appendFile } from "node:fs/promises";
import { existsSync, watch } from "node:fs";
import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { joinSession, createCanvas, CanvasError } from "@microsoft/copilot-sdk/extension";
import * as studio from "./studio.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const UI_FILE = join(HERE, "ui.html");
const EXTENSION_PATH = process.env.EXTENSION_PATH || fileURLToPath(import.meta.url);
const CANVAS_TITLE = studio.canvasLabel(EXTENSION_PATH);
let session = null;
let serverPromise = null;
let watcher = null;
const sseClients = new Set();

function toCanvasError(err) {
    if (err instanceof CanvasError) return err;
    return new CanvasError(err?.code || "studio_error", String(err?.message ?? err));
}

async function state() {
    const [environments, runs, lex, settings] = await Promise.all([studio.loadEnvironments(), studio.listRuns(), studio.loadLexicon(), studio.loadSettings()]);
    const envs = await Promise.all(environments.map(async (e) => ({ ...e, profile: await studio.profileStatus(e) })));
    return { environments: envs, runs, voices: lex.voices, tiers: studio.TIERS, voiceover: studio.VOICEOVER, models: studio.MODELS, modes: studio.MODES,
        langs: studio.LANGS, archivable: studio.ARCHIVABLE, access: studio.ACCESS.map(({ id, label, hint }) => ({ id, label, hint })),
        profile_states: studio.PROFILE_STATES, report_langs: studio.REPORT_LANGS, settings, speech_endpoint: studio.speechEndpoint(),
        speech_env: !!process.env.AZURE_SPEECH_ENDPOINT, delivery_root: studio.deliveryRoot(), accounts: studio.appAccounts(), dataRoot: studio.DATA_ROOT };
}

function runSummary(r) {
    const st = r.status || {};
    return { id: r.id, title: r.title, languages: r.languages, slides: r.slides, voiceover: r.voiceover, duration_tier: r.duration_tier, environments: r.environments,
        phase: st.phase, message: st.message, progress: st.progress, session: st.session || null, updated: st.updated, dir: r.dir,
        needs_you: /^action requise/i.test(st.message || ""), coherence: st.coherence || null,
        output_dir: r.output_dir, outputs: (r.outputs || []).map((f) => f.path) };
}

// ---------- local HTTP server ----------

function emit(event, payload) {
    const msg = `event: ${event}\ndata: ${JSON.stringify(payload)}\n\n`;
    for (const res of sseClients) res.write(msg);
}

function sendJson(res, status, body) {
    res.writeHead(status, { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" });
    res.end(JSON.stringify(body));
}

function readBody(req) {
    return new Promise((done, fail) => {
        const parts = [];
        let size = 0;
        req.on("data", (c) => {
            size += c.length;
            if (size > 256 * 1024) {
                fail(new studio.StudioError("too_large", "Requête trop volumineuse"));
                req.destroy();
                return;
            }
            parts.push(c);
        });
        req.on("end", () => {
            try {
                done(parts.length ? JSON.parse(Buffer.concat(parts).toString("utf8")) : {});
            } catch {
                fail(new studio.StudioError("bad_json", "JSON invalide"));
            }
        });
        req.on("error", fail);
    });
}

function launchShell(target) {
    // Tests (dev/e2e_canvas.mjs): record the target instead of opening it.
    if (process.env.GITHUB_DEMO_STUDIO_OPEN_LOG) return appendFile(process.env.GITHUB_DEMO_STUDIO_OPEN_LOG, target + "\n", "utf8");
    return new Promise((done, fail) => {
        const child = spawn("explorer.exe", [target], { detached: true, stdio: "ignore" });
        child.once("error", fail);
        child.once("spawn", () => {
            child.unref();
            done();
        });
    });
}

function safeUrl(value) {
    try {
        const u = new URL(String(value));
        if (u.protocol === "ghapp:") return /^ghapp:\/\/sessions\/[0-9a-f-]{36}$/i.test(u.href) ? u.href : null;
        return u.protocol === "https:" && /(^|\.)(github\.com|ghe\.com)$/i.test(u.hostname) ? u.href : null;
    } catch {
        return null;
    }
}

async function route(req, res, token) {
    const url = new URL(req.url ?? "/", "http://127.0.0.1");
    if (url.pathname === "/favicon.ico") {
        res.writeHead(204);
        return res.end();
    }
    if (req.method === "GET" && url.pathname === "/") {
        const html = (await readFile(UI_FILE, "utf8")).replace("__STUDIO_TOKEN__", token);
        res.writeHead(200, { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" });
        return res.end(html);
    }
    if (req.method === "GET" && url.pathname === "/events") {
        if (url.searchParams.get("t") !== token) return sendJson(res, 403, { error: "Accès refusé" });
        res.writeHead(200, { "Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-store", Connection: "keep-alive" });
        res.write("retry: 3000\n\n");
        sseClients.add(res);
        req.on("close", () => sseClients.delete(res));
        return;
    }
    if (req.method === "GET" && url.pathname.startsWith("/audio/")) {
        if (url.searchParams.get("t") !== token) return sendJson(res, 403, { error: "Accès refusé" });
        const rel = decodeURIComponent(url.pathname.slice("/audio/".length));
        if (!/^[a-z0-9]+\/[\w.-]+\.wav$/i.test(rel)) return sendJson(res, 400, { error: "Nom invalide" });
        const file = join(studio.PRON_DIR, ...rel.split("/"));
        if (!existsSync(file)) return sendJson(res, 404, { error: "Introuvable" });
        res.writeHead(200, { "Content-Type": "audio/wav", "Cache-Control": "no-store" });
        return res.end(await readFile(file));
    }
    if (!url.pathname.startsWith("/api/")) return sendJson(res, 404, { error: "Introuvable" });
    // Custom header: a page from another origin cannot call these endpoints without a CORS preflight.
    if (req.headers["x-studio-token"] !== token) return sendJson(res, 403, { error: "Accès refusé" });
    if (req.method === "GET") {
        switch (url.pathname) {
            case "/api/state":
                return sendJson(res, 200, await state());
            case "/api/lexicon":
                return sendJson(res, 200, await studio.loadLexicon());
            case "/api/run":
                return sendJson(res, 200, await studio.getRun(String(url.searchParams.get("id") || "")));
            default:
                return sendJson(res, 404, { error: "Introuvable" });
        }
    }
    if (req.method !== "POST") return sendJson(res, 405, { error: "Méthode non autorisée" });
    const body = await readBody(req);
    switch (url.pathname) {
        case "/api/prompt": {
            await studio.loadSettings();
            const brief = await studio.validateBrief(body.brief || {});
            const id = body.run_id || `${studio.today()}-${studio.slugify(brief.title)}`;
            brief.output_dir = studio.outputDir(id);
            return sendJson(res, 200, { prompt: studio.kickoffPrompt(brief, join(studio.RUNS, id)) });
        }
        case "/api/brief": {
            const r = await studio.saveBrief(body.brief || {}, { runId: body.run_id || undefined });
            emit("runs", {});
            return sendJson(res, 200, { id: r.id, dir: r.dir });
        }
        case "/api/launch": {
            const r = await studio.saveBrief(body.brief || {}, { runId: body.run_id || undefined });
            const status = await studio.launchRun(session, r.id, { where: body.where || "chat", model: body.model || "", mode: body.mode || "autopilot" });
            emit("runs", {});
            return sendJson(res, 200, { id: r.id, status });
        }
        case "/api/relaunch": {
            const status = await studio.relaunchRun(session, String(body.run_id || ""), { where: body.where, model: body.model, mode: body.mode });
            emit("runs", {});
            return sendJson(res, 200, { status });
        }
        case "/api/archive": {
            const r = await studio.archiveRun(String(body.run_id || ""), { force: body.force === true });
            emit("runs", {});
            return sendJson(res, 200, r);
        }
        case "/api/env":
            return sendJson(res, 200, await studio.saveEnvironment(body.env || {}));
        case "/api/env-check": {
            const check = await studio.checkEnvironment(String(body.id || ""));
            emit("runs", {});
            return sendJson(res, 200, check);
        }
        case "/api/profile-login":
        case "/api/profile-check": {
            const st = await studio.profileLogin(String(body.id || ""), { check: url.pathname === "/api/profile-check" });
            emit("runs", {});
            return sendJson(res, 200, st || {});
        }
        case "/api/settings": {
            const s = await studio.saveSettings(body.settings || {});
            emit("runs", {});
            return sendJson(res, 200, s);
        }
        case "/api/speech-check":
            return sendJson(res, 200, await studio.speechCheck(body.endpoint ? String(body.endpoint) : ""));
        case "/api/doctor":
            return sendJson(res, 200, await studio.doctor());
        case "/api/env-delete":
            return sendJson(res, 200, await studio.deleteEnvironment(String(body.id || "")));
        case "/api/term":
            return sendJson(res, 200, await studio.addUserTerm(body));
        case "/api/term-delete":
            return sendJson(res, 200, await studio.removeUserTerm(String(body.term || "")));
        case "/api/pron":
            return sendJson(res, 200, await studio.pronTest(body.term, body.lang, body.say));
        case "/api/reading":
            return sendJson(res, 200, await studio.setUserReading(body.term, body.lang, body.say));
        case "/api/open": {
            if (body.url) {
                const target = safeUrl(body.url);
                if (!target) return sendJson(res, 400, { error: "Lien non autorisé" });
                await launchShell(target);
                return sendJson(res, 200, { ok: true });
            }
            if (!studio.isAllowedPath(body.path) || !existsSync(body.path)) return sendJson(res, 404, { error: "Dossier ou fichier introuvable (ou non autorisé)" });
            await launchShell(body.path);
            return sendJson(res, 200, { ok: true });
        }
        default:
            return sendJson(res, 404, { error: "Introuvable" });
    }
}

function watchRuns() {
    if (watcher) return;
    let timer = null;
    try {
        watcher = watch(studio.DATA_ROOT, { recursive: true }, (_ev, file) => {
            const f = String(file || "");
            if (!/(status|brief|project|settings)\.json$|environments\.json$|[\\/]out[\\/]|^logins[\\/]/i.test(f)) return;
            clearTimeout(timer);
            timer = setTimeout(() => emit("runs", {}), 500);
        });
    } catch {
        watcher = null;
    }
}

function ensureServer() {
    serverPromise ??= (async () => {
        await mkdir(studio.RUNS, { recursive: true });
        await studio.loadEnvironments();
        await studio.loadSettings();
        studio.cleanPron().catch(() => {});
        const token = randomBytes(18).toString("hex");
        const srv = createServer((req, res) => {
            route(req, res, token).catch((err) => {
                if (res.headersSent) return res.end();
                sendJson(res, err?.code ? 400 : 500, { error: String(err?.message ?? err) });
            });
        });
        await new Promise((done, fail) => {
            srv.once("error", fail);
            srv.listen(0, "127.0.0.1", done);
        });
        watchRuns();
        return { srv, url: `http://127.0.0.1:${srv.address().port}/` };
    })().catch((err) => {
        serverPromise = null;
        throw err;
    });
    return serverPromise;
}

setInterval(() => {
    for (const res of sseClients) res.write(": ping\n\n");
}, 25_000).unref();

// ---------- canvas ----------

const briefSchema = {
    type: "object",
    properties: {
        title: { type: "string" },
        scenario: { type: "string" },
        audience: { type: "string" },
        languages: { type: "array", items: { type: "string", enum: Object.keys(studio.LANGS) } },
        voices: { type: "object", additionalProperties: { type: "string" } },
        pt_locale: { type: "string", enum: ["pt-BR", "pt-PT"] },
        slides: { type: "boolean" },
        voiceover: { type: "string", enum: studio.VOICEOVER.map((v) => v.id), description: "with (narrated, default), without (no voice-over), both." },
        duration_tier: { type: "string", enum: studio.TIERS.map((t) => t.id) },
        environments: { type: "array", items: { type: "string" }, description: "Ids from environments.json (get_state)." },
        desktop_consent: { type: "boolean", description: "The user authorizes the production session to record automatically the window of a desktop-app environment (kind app, e.g. copilot-app) with window_rec: that window only, no sound." },
        key_message: { type: "string", description: "Optional: key message of the demo (coherence sheet, references/coherence.md)." },
        features: { description: "Optional: GitHub features to show, a list or one per line.", anyOf: [{ type: "string" }, { type: "array" }] },
        proofs: { description: "Optional: proofs expected on screen, a list or one per line.", anyOf: [{ type: "string" }, { type: "array" }] },
        narrative_sources: { description: "Optional: local paths or URLs of sales narrative sources, read at framing, never quoted in the video.", anyOf: [{ type: "string" }, { type: "array" }] },
        notes: { type: "string" },
    },
    required: ["title", "scenario", "languages", "duration_tier", "environments"],
    additionalProperties: false,
};
const launchProps = {
    where: { type: "string", description: "chat (default) or the id of an environment that has app_project_id (project session with a worktree)." },
    model: { type: "string", enum: studio.MODELS.map((m) => m.id) },
    mode: { type: "string", enum: studio.MODES },
};

const canvas = createCanvas({
    id: "github-demo-studio",
    displayName: CANVAS_TITLE,
    description:
        "Brief d'une démo vidéo GitHub (scénario, langues fr/en/es/pt, avec ou sans slides, avec ou sans voice-over, durée 1 à 30+ min, environnements présélectionnés), lancement de la production dans une nouvelle session (skill github-demo-video), suivi des productions, environnements et lexique technique avec test de prononciation.",
    inputSchema: {
        type: "object",
        properties: {
            tab: { type: "string", enum: ["new", "runs", "envs", "lex", "settings"], description: "Onglet affiché à l'ouverture." },
        },
        additionalProperties: false,
    },
    actions: [
        {
            name: "get_state",
            description: "Environnements (avec droits), productions (phase, message, sorties), voix par langue, paliers de durée, options de voice-over, modèles et modes de lancement.",
            handler: async () => {
                try {
                    const s = await state();
                    return { ...s, runs: s.runs.map(runSummary) };
                } catch (e) { throw toCanvasError(e); }
            },
        },
        {
            name: "create_brief",
            description: "Enregistre un brief (nouvelle production) ; avec launch=true, crée aussi la session de production. Retourne l'id, le dossier et le statut.",
            inputSchema: { type: "object", properties: { brief: briefSchema, launch: { type: "boolean" }, ...launchProps }, required: ["brief"], additionalProperties: false },
            handler: async (ctx) => {
                try {
                    const r = await studio.saveBrief(ctx.input.brief);
                    let status = (await studio.getRun(r.id)).status;
                    if (ctx.input.launch) status = await studio.launchRun(session, r.id, ctx.input);
                    emit("runs", {});
                    return { id: r.id, dir: r.dir, status };
                } catch (e) { throw toCanvasError(e); }
            },
        },
        {
            name: "prefill_form",
            description: "Pré-remplit le formulaire « Nouvelle démo » du canvas (l'utilisateur relit puis lance lui-même).",
            inputSchema: { type: "object", properties: { brief: { type: "object" } }, required: ["brief"], additionalProperties: false },
            handler: async (ctx) => {
                emit("prefill", { brief: ctx.input.brief });
                return { prefilled: true, listeners: sseClients.size };
            },
        },
        {
            name: "launch_run",
            description: "Crée une session de production pour un brief déjà enregistré (id d'une production). where, model et mode omis : ceux du dernier lancement de cette production.",
            inputSchema: { type: "object", properties: { run_id: { type: "string" }, ...launchProps }, required: ["run_id"], additionalProperties: false },
            handler: async (ctx) => {
                try {
                    const { run_id, ...options } = ctx.input;
                    const status = await studio.relaunchRun(session, run_id, options);
                    emit("runs", {});
                    return status;
                } catch (e) { throw toCanvasError(e); }
            },
        },
        {
            name: "archive_run",
            description: `Retire une production de la liste (dossier déplacé dans ${studio.ARCHIVE}) : phases ${studio.ARCHIVABLE.join(", ")} ; autre phase seulement avec force=true (production dont la session s'est arrêtée).`,
            inputSchema: { type: "object", properties: { run_id: { type: "string" }, force: { type: "boolean" } }, required: ["run_id"], additionalProperties: false },
            handler: async (ctx) => {
                try {
                    const r = await studio.archiveRun(ctx.input.run_id, { force: ctx.input.force === true });
                    emit("runs", {});
                    return r;
                } catch (e) { throw toCanvasError(e); }
            },
        },
        {
            name: "update_run_status",
            description: "Met à jour l'avancement d'une production (phase, message, progress 0..1). Équivalent de tools/status.py.",
            inputSchema: { type: "object", properties: { run_id: { type: "string" }, phase: { type: "string" }, message: { type: "string" }, progress: { type: "number", minimum: 0, maximum: 1 } }, required: ["run_id"], additionalProperties: false },
            handler: async (ctx) => {
                try {
                    const { run_id, ...fields } = ctx.input;
                    const st = await studio.updateStatus(run_id, fields);
                    emit("runs", {});
                    return st;
                } catch (e) { throw toCanvasError(e); }
            },
        },
        {
            name: "upsert_environment",
            description: "Ajoute ou modifie un environnement de démo ; en modification, seuls les champs donnés changent (id, label, kind repository|organization|enterprise|app|other, host, url, extra_urls, account, gh_env, content, access read|contribute|maintain|admin, can_create, can_bypass, can_delete, permissions = précisions sur les droits, app_project_id, local_path, edge_profile, default ; pour une app de bureau : app_id, window_title, observe blind|open, drive native-tools|computer-use, recorder).",
            inputSchema: { type: "object", properties: { env: { type: "object" } }, required: ["env"], additionalProperties: false },
            handler: async (ctx) => {
                try {
                    const e = await studio.saveEnvironment(ctx.input.env);
                    emit("runs", {});
                    return e;
                } catch (e) { throw toCanvasError(e); }
            },
        },
        {
            name: "check_environment",
            description: "Vérifie l'accès à un environnement avec le compte que la session de production utilisera (compte de l'app, préfixe gh, compte par défaut, puis gh auth login) : login, rôle réel (repository, organisation ou enterprise), écart avec les droits déclarés. Appels d'API en lecture seule.",
            inputSchema: { type: "object", properties: { id: { type: "string" } }, required: ["id"], additionalProperties: false },
            handler: async (ctx) => {
                try {
                    const check = await studio.checkEnvironment(ctx.input.id);
                    emit("runs", {});
                    return check;
                } catch (e) { throw toCanvasError(e); }
            },
        },
        {
            name: "save_settings",
            description: "Réglages du Studio : name (prénom dans les consignes), report_language fr|en (comptes rendus), delivery_dir (chemin complet ; vide = Téléchargements), speech_endpoint (https://<ressource>.cognitiveservices.azure.com ; vide = pas de voice-over possible). Seuls les champs donnés changent.",
            inputSchema: { type: "object", properties: { name: { type: "string" }, report_language: { type: "string", enum: Object.keys(studio.REPORT_LANGS) },
                delivery_dir: { type: "string" }, speech_endpoint: { type: "string" } }, additionalProperties: false },
            handler: async (ctx) => {
                try {
                    const s = await studio.saveSettings(ctx.input || {});
                    emit("runs", {});
                    return s;
                } catch (e) { throw toCanvasError(e); }
            },
        },
        {
            name: "add_term",
            description: "Ajoute un terme au lexique personnel. say = forme orale en narration anglaise ; say_fr / say_es / say_pt = réécriture lue par la voix française, espagnole ou portugaise (sans changer d'accent), à choisir avec le test de prononciation.",
            inputSchema: { type: "object", properties: { term: { type: "string" }, cat: { type: "string", enum: ["product", "jargon", "ui", "acronym"] }, say: { type: "string" }, say_fr: { type: "string" }, say_es: { type: "string" }, say_pt: { type: "string" }, native: { type: "boolean" }, note: { type: "string" } }, required: ["term"], additionalProperties: false },
            handler: async (ctx) => {
                try { return await studio.addUserTerm(ctx.input); } catch (e) { throw toCanvasError(e); }
            },
        },
        {
            name: "focus",
            description: "Affiche un onglet du canvas : new, runs, envs, lex, settings.",
            inputSchema: { type: "object", properties: { tab: { type: "string", enum: ["new", "runs", "envs", "lex", "settings"] } }, required: ["tab"], additionalProperties: false },
            handler: async (ctx) => {
                emit("focus", { tab: ctx.input.tab });
                return { focused: ctx.input.tab, listeners: sseClients.size };
            },
        },
    ],
    open: async (ctx) => {
        const { url } = await ensureServer();
        const tab = ctx.input?.tab;
        return { title: CANVAS_TITLE, url: tab ? `${url}?tab=${encodeURIComponent(tab)}` : url };
    },
});

// In a session on this repository, the copy of the session's checkout stays silent next to the installed canvas
// (studio.declaresCanvas: create .branch-canvas at the root of the checkout to try a branch's canvas in the app).
session = await joinSession(studio.declaresCanvas(EXTENSION_PATH) ? { canvases: { definitions: [canvas] } } : {});
