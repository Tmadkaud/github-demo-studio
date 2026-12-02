// Unit tests of the canvas domain logic (studio.mjs) with a simulated session: launch (« Lancer la production »,
// studio.launchRun), relaunch, list and archive of productions, copies of the canvas. No app, no network, data in a
// temporary folder.
//   node dev/test_launch.mjs
// Exit code 1 when a check fails.
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const TMP = mkdtempSync(join(tmpdir(), "gds-launch-"));
process.env.COPILOT_HOME = join(TMP, "copilot");
process.env.GITHUB_DEMO_STUDIO_HOME = join(TMP, "data");
const INSTALLED = join(process.env.COPILOT_HOME, "skills", "github-demo-video");
mkdirSync(INSTALLED, { recursive: true });
writeFileSync(join(INSTALLED, "SKILL.md"), "---\nname: github-demo-video\ndescription: test\n---\n");
const studio = await import(pathToFileURL(join(ROOT, ".github", "extensions", "github-demo-studio", "studio.mjs")).href);

const report = [];
const check = (name, ok, detail = "") => report.push(`${ok ? "OK  " : "FAIL"} ${name}${detail && !ok ? " : " + detail : ""}`);
const LINK = "ghapp://sessions/0f1e2d3c-4b5a-4968-8776-655443322110";
const MISSING = "Tool 'create_session' does not exist.";
const settle = () => new Promise((r) => setTimeout(r, 50));

function mockSession({ execute, send } = {}) {
    const handlers = new Set();
    const sent = [];
    return {
        sent,
        handlers,
        emit: (event) => [...handlers].forEach((h) => h(event)),
        rpc: execute ? { tools: { execute } } : {},
        on: (h) => (handlers.add(h), () => handlers.delete(h)),
        send: send || (async (options) => (sent.push(options), "message-1")),
    };
}

async function newRun(title, extra = {}) {
    const r = await studio.saveBrief({ title, scenario: "Scénario de test du lancement, sans production réelle.", languages: ["en"],
        duration_tier: "1", environments: ["bassoon"], ...extra });
    return r.id;
}

const requestArgs = (prompt) => JSON.parse(prompt.slice(prompt.indexOf("{"), prompt.lastIndexOf("}") + 1));

try {
    // Productions use the installed skill, never the checkout of a branch.
    let id = await newRun("Test skill installée");
    let run = await studio.getRun(id);
    const preview = studio.kickoffPrompt(run.brief, run.dir);
    check("kickoff : SKILL.md de la skill installée", preview.includes(join(INSTALLED, "SKILL.md")) && preview.includes(join(INSTALLED, "tools")),
        preview.split("\n")[0]);

    // 1. Direct route: the app runs create_session for the canvas.
    let calls = [];
    let s = mockSession({ execute: async (p) => (calls.push(p), { resultType: "success", textResultForLlm: `Created child chat 'x' (session_id: y). Link to it with ${LINK}.` }) });
    let st = await studio.launchRun(s, id, { mode: "plan" });
    check("direct : session créée et lien enregistré", st.route === "direct" && st.phase === "cadrage" && st.session === LINK, JSON.stringify(st));
    check("direct : arguments de create_session", calls.length === 1 && calls[0].name === "create_session" && calls[0].arguments.session_kind === "chat"
        && calls[0].arguments.kickoff.mode === "plan" && calls[0].arguments.kickoff.prompt.includes(join(INSTALLED, "SKILL.md")));
    check("direct : aucun message à l'agent", s.sent.length === 0);

    // 2. The case of 02/12/2026: idle conversation, the app refuses the direct call -> the agent of the conversation creates it.
    id = await newRun("Test repli vers l'agent");
    run = await studio.getRun(id);
    s = mockSession({ execute: async () => ({ resultType: "failure", textResultForLlm: MISSING, error: MISSING }) });
    st = await studio.launchRun(s, id, { mode: "autopilot", model: "claude-sonnet-5.5" });
    check("repli : statut lancement, route agent", st.phase === "lancement" && st.route === "agent" && st.message.includes(MISSING), JSON.stringify(st));
    check("repli : un message à l'agent, affichage court", s.sent.length === 1 && s.sent[0].prompt.includes("create_session")
        && s.sent[0].displayPrompt.startsWith(studio.CANVAS_NAME) && s.sent[0].displayPrompt.length < 150);
    const args = requestArgs(s.sent[0].prompt);
    check("repli : arguments JSON complets", args.name === st.session_name && args.session_kind === "chat" && args.coordinate_with_creator === false
        && args.kickoff.mode === "autopilot" && args.kickoff.model === "claude-sonnet-5.5", JSON.stringify(args));
    const kickoffFile = join(run.dir, "kickoff.md");
    check("repli : kickoff court vers kickoff.md", args.kickoff.prompt.includes(kickoffFile) && args.kickoff.prompt.length < 400
        && existsSync(kickoffFile) && readFileSync(kickoffFile, "utf8").includes(join(INSTALLED, "SKILL.md")));
    // the agent calls create_session: an unrelated session first, then ours
    s.emit({ type: "tool.execution_start", data: { toolCallId: "other", toolName: "create_session", arguments: { name: "Autre session" } } });
    s.emit({ type: "tool.execution_complete", data: { toolCallId: "other", success: true, result: { content: "Link to it with ghapp://sessions/11111111-2222-4333-8444-555555555555." } } });
    s.emit({ type: "tool.execution_start", data: { toolCallId: "c1", toolName: "create_session", arguments: args } });
    s.emit({ type: "tool.execution_complete", data: { toolCallId: "c1", success: true, result: { content: `Created child chat. Link to it with ${LINK}.` } } });
    await settle();
    st = (await studio.getRun(id)).status;
    check("repli : lien de la bonne session enregistré", st.session === LINK && st.phase === "cadrage", JSON.stringify(st));
    check("repli : écoute arrêtée après le lien", s.handlers.size === 0);
    // relaunch of the same run: the link of the previous session is cleared until the new one is known
    s = mockSession({ execute: async () => ({ resultType: "failure", error: MISSING }) });
    st = await studio.launchRun(s, id, {});
    check("relance : ancien lien effacé", st.session === "" && st.route === "agent", JSON.stringify(st));

    // 3. Exception during the direct call, or no direct call at all: same fallback.
    id = await newRun("Test exception");
    s = mockSession({ execute: async () => { throw new Error("connection reset"); } });
    st = await studio.launchRun(s, id, {});
    check("exception directe : repli vers l'agent", st.route === "agent" && s.sent.length === 1 && st.message.includes("connection reset"));
    id = await newRun("Test sans tools.execute");
    s = mockSession({});
    st = await studio.launchRun(s, id, {});
    check("sans tools.execute : repli vers l'agent", st.route === "agent" && s.sent.length === 1);

    // 4. Project session (environment with a repository in the app).
    id = await newRun("Test session projet");
    s = mockSession({ execute: async () => ({ resultType: "failure", error: MISSING }) });
    await studio.launchRun(s, id, { where: "bassoon" });
    const p = requestArgs(s.sent[0].prompt);
    check("projet : session_kind, project_id, worktree", p.session_kind === "project" && p.project_id === "48af413a-54e8-4859-8930-cf598f8a47a5"
        && p.workspace_type === "worktree", JSON.stringify(p));

    // 5. The message to the agent is refused: blocked, with both reasons.
    id = await newRun("Test envoi refusé");
    s = mockSession({ execute: async () => ({ resultType: "failure", error: MISSING }), send: async () => { throw new Error("session disconnected"); } });
    let thrown = null;
    try { await studio.launchRun(s, id, {}); } catch (e) { thrown = e; }
    st = (await studio.getRun(id)).status;
    check("envoi refusé : erreur et statut bloqué", thrown?.code === "create_failed" && st.phase === "bloqué" && st.message.includes("session disconnected")
        && st.message.includes(MISSING) && s.handlers.size === 0, JSON.stringify(st));

    // 6. Name of the canvas: installed copy, or copy of a branch.
    const installedExt = join(process.env.COPILOT_HOME, "extensions", "github-demo-studio", "extension.mjs");
    const branchExt = join(TMP, "worktree", ".github", "extensions", "github-demo-studio", "extension.mjs");
    check("nom : canvas installé", studio.canvasLabel(installedExt, () => "main") === studio.CANVAS_NAME);
    check("nom : canvas installé, chemin \\\\?\\", studio.canvasLabel("\\\\?\\" + installedExt, () => "main") === studio.CANVAS_NAME);
    check("nom : canvas d'une branche", studio.canvasLabel(branchExt, () => "fix/x") === `${studio.CANVAS_NAME} (branche fix/x)`);
    check("nom : branche inconnue", studio.canvasLabel(branchExt, () => "") === `${studio.CANVAS_NAME} (branche du repository)`);

    // 7. Only one canvas in a session on the repository: the copy of the checkout stays silent next to the installed one.
    const has = (...paths) => (p) => paths.some((x) => (x === "marker" ? p.endsWith(studio.BRANCH_CANVAS_MARKER) : p === x));
    check("copies : l'installée se déclare", studio.declaresCanvas(installedExt, has()) === true);
    check("copies : celle du checkout, canvas non installé", studio.declaresCanvas(branchExt, has()) === true);
    check("copies : celle du checkout se tait à côté de l'installée", studio.declaresCanvas(branchExt, has(studio.INSTALLED_EXTENSION)) === false);
    check("copies : .branch-canvas la réactive", studio.declaresCanvas(branchExt, has(studio.INSTALLED_EXTENSION, "marker")) === true);

    // 8. Link of the session: tools/status.py --session also takes a bare id (runs of 02/12/2026).
    const uuid = "4903f833-e9e7-45a9-b1ae-9172329c4246";
    check("lien : id nu", studio.sessionUrl(uuid) === `ghapp://sessions/${uuid}`);
    check("lien : déjà un lien", studio.sessionUrl(LINK) === LINK);
    check("lien : dans un texte", studio.sessionUrl(`voir ${LINK}.`) === LINK);
    check("lien : vide ou invalide", studio.sessionUrl("") === "" && studio.sessionUrl("pas-un-id") === "" && studio.sessionUrl(undefined) === "");

    // 9. List: instants compared (UTC from the canvas, +01:00 from status.py), bare ids normalized.
    const older = await newRun("Test tri ancien");
    const newer = await newRun("Test tri récent");
    const statusFile = async (rid) => join((await studio.getRun(rid)).dir, "status.json");
    await studio.writeJson(await statusFile(older), { phase: "montage", updated: "2026-12-02T22:54:51+01:00", session: uuid });
    await studio.writeJson(await statusFile(newer), { phase: "montage", updated: "2026-12-02T21:59:00.000Z" });
    let runs = (await studio.listRuns()).filter((r) => r.id === older || r.id === newer).map((r) => r.id);
    check("liste : tri par instant", runs[0] === newer && runs[1] === older, runs.join(", "));
    check("liste : id nu normalisé", (await studio.listRuns()).find((r) => r.id === older).status.session === `ghapp://sessions/${uuid}`);

    // 10. Relaunch keeps the choices of the last launch.
    id = await newRun("Test relance");
    s = mockSession({ execute: async () => ({ resultType: "failure", error: MISSING }) });
    await studio.launchRun(s, id, { where: "bassoon", model: "claude-sonnet-5.5", mode: "plan" });
    st = (await studio.getRun(id)).status;
    check("relance : choix du lancement enregistrés", st.launch?.where === "bassoon" && st.launch?.model === "claude-sonnet-5.5" && st.launch?.mode === "plan",
        JSON.stringify(st.launch));
    s = mockSession({ execute: async () => ({ resultType: "failure", error: MISSING }) });
    await studio.relaunchRun(s, id, {});
    let a2 = requestArgs(s.sent[0].prompt);
    check("relance : mêmes choix", a2.session_kind === "project" && a2.kickoff.model === "claude-sonnet-5.5" && a2.kickoff.mode === "plan", JSON.stringify(a2));
    s = mockSession({ execute: async () => ({ resultType: "failure", error: MISSING }) });
    await studio.relaunchRun(s, id, { where: "chat", mode: "autopilot" });
    a2 = requestArgs(s.sent[0].prompt);
    check("relance : choix explicites", a2.session_kind === "chat" && a2.kickoff.mode === "autopilot" && a2.kickoff.model === "claude-sonnet-5.5", JSON.stringify(a2));

    // 11. The agent never creates the session: the production says so after the wait.
    id = await newRun("Test lien jamais reçu");
    s = mockSession({ execute: async () => ({ resultType: "failure", error: MISSING }) });
    await studio.launchRun(s, id, { linkWaitMs: 40 });
    await new Promise((r) => setTimeout(r, 150));
    st = (await studio.getRun(id)).status;
    check("attente : message après le délai", st.phase === "lancement" && st.message.includes("non reçu") && s.handlers.size === 0, st.message);

    // 12. Archive: only productions that no session writes in any more.
    await studio.writeJson(await statusFile(older), { phase: "montage", updated: new Date().toISOString() });
    thrown = null;
    try { await studio.archiveRun(older); } catch (e) { thrown = e; }
    check("retrait : refusé pendant la production", thrown?.code === "run_active" && existsSync(join(studio.RUNS, older)));
    id = await newRun("Test retrait");
    await studio.updateStatus(id, { phase: "bloqué", message: "test" });
    const archived = await studio.archiveRun(id);
    check("retrait : dossier déplacé dans archive", !existsSync(join(studio.RUNS, id)) && existsSync(join(archived.to, "brief.json"))
        && archived.to.startsWith(studio.ARCHIVE) && !(await studio.listRuns()).some((r) => r.id === id));
    for (const bad of ["..\\..\\copilot", "../data", "", "a/b"]) {
        thrown = null;
        try { await studio.getRun(bad); } catch (e) { thrown = e; }
        check(`identifiant refusé : ${JSON.stringify(bad)}`, thrown?.code === "unknown_run");
    }
    thrown = null;
    try { await studio.saveBrief({ title: "x", scenario: "Scénario assez long pour être valide.", languages: ["en"], duration_tier: "1", environments: ["bassoon"] }, { runId: "..\\evil" }); }
    catch (e) { thrown = e; }
    check("brief : identifiant de run refusé", thrown?.code === "unknown_run" && !existsSync(join(TMP, "data", "evil")));
} catch (e) {
    check("exécution", false, String(e?.stack || e));
} finally {
    rmSync(TMP, { recursive: true, force: true });
}
console.log(report.join("\n"));
const failed = report.filter((l) => l.startsWith("FAIL")).length;
console.log(failed ? `${failed} check(s) failed` : `OK (${report.length} checks)`);
process.exitCode = failed ? 1 : 0;
