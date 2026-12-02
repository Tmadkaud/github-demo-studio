"""End-to-end render of a project: TTS -> timelines -> Remotion -> QA -> out/.

  python render.py <project> [--lang fr en] [--sids S1 S2] [--voiceover with|without|both] [--skip-tts]
                   [--no-qa] [--no-ocr] [--stills KEY:SCENE:F1,F2 ...] [--publish] [--concurrency 6]
  python render.py <project> --publish-only

--voiceover overrides project.json "voiceover" (with = narrated, without = no voice-over: timing from the
  on-screen text and the footage, file names suffixed _sans-voice-over..., both = the two versions).
--stills renders review PNGs only (build/stills/), e.g. --stills S3:0:30,150 S3:2:60.
--publish copies the videos rendered by this run and README.txt to project.json "output_dir".
--publish-only (no render) rewrites README.txt and copies every out/<lang>/*.mp4 to output_dir
  (use it once at the end when several partial renders ran).
--resume skips the videos already in build/renders that are newer than their timeline (after an
  interrupted run); they are still checked (QA) and copied to out/.
Runs at below-normal priority and keeps Windows from idle sleep while it runs (closing a laptop lid still
puts it to sleep: keep it open and on AC power); when render.mjs fails (e.g. net::ERR_NETWORK_CHANGED after
a sleep), the unfinished videos are rendered once more.
Progress goes to status.json (read by the canvas). The run ends « à vérifier » while the coherence sheet does not
pass `coherence.py lint --stage final` (scenario, GitHub feature, sales message: references/coherence.md); the
result goes to status.json ("coherence") and a summary of the sheet to the README.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as build_mod  # noqa: E402
import coherence as coherence_mod  # noqa: E402
import tts as tts_mod  # noqa: E402
from common import ENGINE, FPS, Project, load_json, save_json, sync_engine  # noqa: E402
from lexicon import Lexicon  # noqa: E402


def fmt(sec):
    m, s = divmod(int(round(sec)), 60)
    return f"{m}:{s:02d}"


def below_normal():
    """Below-normal priority; on Windows, also keeps the system from idle sleep while this process runs
    (ES_SYSTEM_REQUIRED: the screen can still lock, and closing a laptop lid still sleeps the PC). A sleep in
    the middle of a render breaks Remotion's local server (net::ERR_NETWORK_CHANGED, seen on 30/11/2026)."""
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.SetPriorityClass(k32.GetCurrentProcess(), 0x4000)
        k32.SetThreadExecutionState(0x80000000 | 0x00000001)


def run_jobs(p, name, spec, jobs, on_line=None, retries=1):
    """Runs render.mjs on jobs; when it fails (e.g. network change after a sleep), runs the jobs
    that did not finish once more, with a fresh bundle."""
    done = set()

    def track(line):
        if line.startswith("RENDERED "):
            done.add(os.path.normcase(line[len("RENDERED "):].rsplit(" ", 5)[0]))
        if on_line:
            on_line(line)

    remaining = list(jobs)
    for attempt in range(retries + 1):
        jobs_path = p.path("build", name)
        save_json(jobs_path, dict(spec, jobs=remaining))
        try:
            run_node(jobs_path, track)
            return
        except SystemExit as e:
            remaining = [j for j in remaining if os.path.normcase(j.get("out", "")) not in done]
            if attempt == retries or not remaining:
                raise
            print(f"render.mjs failed ({str(e).strip().splitlines()[-1][:160] if str(e).strip() else 'no message'}); "
                  f"retrying {len(remaining)} job(s)", flush=True)
            time.sleep(10)


def run_node(jobs_path, on_line=None):
    cmd = ["node", os.path.join(ENGINE, "render.mjs"), jobs_path]
    p = subprocess.Popen(cmd, cwd=ENGINE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    tail = []
    for line in p.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-40:]
        if line.startswith(("PROGRESS", "RENDERED", "BUNDLED", "STILL")):
            print(line, flush=True)
            if on_line:
                on_line(line)
    if p.wait():
        raise SystemExit("render.mjs failed:\n" + "\n".join(tail))


KIND = {"fr": {"hook": "ouverture", "clip": "démo", "outro": "question", "text": "texte", "data": "données"}}


def any_blind(project):
    """True when a timeline of the project contains a blind scene (automatic take of the GitHub Copilot app)."""
    return any(v.get("blind") for v in _timelines(project))


def any_highlights(project):
    """True when a timeline of the project has at least one green highlight."""
    return any(s.get("highlights") for v in _timelines(project) for s in v.get("scenes", []))


def blind_recorders(project):
    """Recorders of the automatic takes behind the blind scenes: "window_rec", or "clipchamp" (takes without recorder info)."""
    used = set()
    for v in _timelines(project):
        for s in v.get("scenes", []):
            if s.get("blind"):
                used.add(os.path.basename(s.get("src") or ""))
                used.update(os.path.basename(g.get("src") or "") for g in s.get("segments", []))
    recs, d = set(), project.path("takes")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not f.endswith(".json") or f.endswith((".report.json", ".rec.json")):
            continue
        t = load_json(os.path.join(d, f), {})
        if t.get("take") and t.get("clip") in used:
            recs.add((t.get("recorder") or {}).get("tool") or "clipchamp")
    return recs


def max_silent_rate(project):
    """Fastest playback rate of a filmed segment in the versions without voice-over (1.0 when none is sped up)."""
    rates = [g.get("rate", 1.0) for v in _timelines(project) if v.get("voiceover") is False
             for s in v.get("scenes", []) for g in s.get("segments", []) if g.get("rate", 1.0) >= 0.01]
    return max(rates, default=1.0)


def _timelines(project):
    d = project.path("build", "timelines")
    if not os.path.isdir(d):
        return []
    return [load_json(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".json")]


def coherence_report(project):
    """Final check of the coherence sheet (dict); a failure of the check never breaks a render."""
    try:
        return coherence_mod.check(project.root, "final").as_dict()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        return {"ok": False, "stage": "final", "errors": [f"contrôle de cohérence impossible : {e}"], "warnings": []}


def final_phase(project, bad, coh=None):
    if bad or (coh is not None and not coh.get("ok")):
        return "à vérifier"
    return "à valider" if any_blind(project) else "terminé"


def coherence_note(coh):
    if coh.get("ok"):
        return ""
    errors = coh.get("errors") or []
    return (f" ; cohérence à vérifier : {len(errors)} problème(s) (python coherence.py lint <projet>)"
            + (f", dont : {errors[0]}" if errors else ""))


REVIEW = " ; séquences de l'app filmées sans être regardées par l'agent : à valider avant diffusion"


def write_readme(project, lex, coh=None):
    out_root = project.path("out")
    native = [c for c in project.languages if c != "en" and lex.terms_mode(c) == "native"]
    speech = ("Narration Azure Speech ; termes techniques écrits en anglais, lus par la voix de la langue sans changer d'accent "
              "(réécritures phonétiques mesurées, lexique de la skill github-demo-video)." if native else
              "Narration Azure Speech (voix multilingues) ; termes techniques prononcés en anglais (lexique de la skill github-demo-video).")
    lines = [f"Vidéos de démonstration - {project.cfg.get('title', project.id)}",
             "Format : MP4 H.264 1920x1080, 30 i/s, audio AAC. " + speech, ""]
    notes = project.cfg.get("readme_notes") or []
    if notes:
        lines += ["À savoir"] + [f"- {n}" for n in notes] + [""]
    lines += coherence_mod.readme_lines(project.root, coh if coh is not None else coherence_report(project))
    any_silent = any_voiced = False
    for lang in project.languages:
        d = os.path.join(out_root, lang)
        if not os.path.isdir(d):
            continue
        info = lex.lang(lang)
        for voiced in (True, False):
            entries = []
            for key, _ in project.storyboards(lang):
                tl_path = build_mod.timeline_path(project, key, lang, voiced)
                if not os.path.exists(tl_path):
                    continue
                v = load_json(tl_path)
                if os.path.exists(os.path.join(d, v["file"])):
                    entries.append(v)
            if not entries:
                continue
            any_silent = any_silent or not voiced
            any_voiced = any_voiced or voiced
            head = f"voix {project.voice(lang, lex)}" if voiced else "sans voice-over"
            lines.append(f"== {info['name']} ({lang}) - {head} ==")
            for v in entries:
                lines.append(f"{lang.upper()}/{v['file']}  -  {fmt(v['total'] / FPS)} ({v['total'] / FPS:.1f} s)")
                for s in v["scenes"]:
                    label = s.get("headline") or s.get("title") or ""
                    kind = KIND["fr"].get(s["type"], s["type"])
                    src = ""
                    if s["type"] == "clip":
                        names = []
                        for seg in s.get("segments", []):
                            n = os.path.basename(seg.get("src") or s["src"])
                            if n not in names:
                                names.append(n)
                        src = f"  [{' + '.join(names or [os.path.basename(s['src'])])}]"
                        if s.get("blind"):
                            src += " (prise automatique de l'app, à vérifier)"
                    lines.append(f"   {s['index'] + 1}. {kind:9s} {s['duration'] / FPS:5.1f} s  {label}{src}")
                lines.append("")
    lines += ["Notes"]
    if any_voiced:
        lead = "Versions narrées : la durée" if any_silent else "La durée"
        lines += [f"- {lead} de chaque scène suit la narration ; les enregistrements d'écran sont accélérés (jusqu'à x2,5) ou figés",
                  "  sur leur dernière image utile (avec un léger zoom avant) pour suivre la voix."]
    if any_highlights(project):
        lines += ["- Les cadres verts sont ajoutés au montage pour pointer l'élément dont parle la scène."]
    if any_blind(project):
        if blind_recorders(project) == {"window_rec"}:
            lines += ["- Séquences « prise automatique de l'app » : un enregistreur automatique (Edge, fenêtre de l'app seule, sans son",
                      "  ni aperçu) a filmé la fenêtre de la GitHub Copilot app pendant qu'elle était pilotée par ses propres outils"]
        else:
            lines += ["- Séquences « prise automatique de l'app » : Clipchamp a enregistré la fenêtre de la GitHub Copilot app pendant qu'une",
                      "  session de l'app ouvrait les vues avec ses propres outils"]
        lines += ["  (navigate_to, navigate_to_github_item, create_session…). Computer Use refusant l'app, l'agent n'a regardé ni ces",
                  "  images ni leur OCR : le montage vient des journaux des conversations (heure de chaque action). À vérifier avant",
                  "  diffusion : noms de la barre latérale, messages de la conversation, notifications, éléments internes. Pas de",
                  "  cadres verts sur ces séquences."]
    if any_silent:
        mx = max_silent_rate(project)
        pace = ("(ni accélérés ni ralentis)" if mx <= 1.0001 else
                f"(x1, ou accélérés jusqu'à x{f'{mx:.2f}'.rstrip('0').rstrip('.').replace('.', ',')} quand le montage le prévoit)")
        lines += ["- Versions sans voice-over : piste audio muette ; chaque scène dure le temps de lire ses textes, et les",
                  f"  enregistrements d'écran passent à leur vitesse de montage {pace}, suivis de 1,2 s d'image fixe."]
    path = os.path.join(out_root, "README.txt")
    os.makedirs(out_root, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")
    return path


def publish_only(p, lex):
    """Copy every video of out/<lang>/ (for the project languages) and the README to output_dir."""
    dest = p.cfg.get("output_dir")
    if not dest:
        raise SystemExit("project.json has no output_dir")
    coh = coherence_report(p)
    readme = write_readme(p, lex, coh)
    published, results = [], []
    for lang in p.languages:
        d = p.path("out", lang)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".mp4"):
                continue
            target = os.path.join(dest, lang.upper(), f)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(os.path.join(d, f), target)
            published.append(target)
            qa = load_json(p.path("build", "qa", lang, os.path.splitext(f)[0] + "_qa.json"), {})
            results.append({"lang": lang, "file": target, "duration_s": qa.get("duration_s"), "qa_ok": qa.get("ok"), "problems": qa.get("problems", [])})
    shutil.copy2(readme, os.path.join(dest, "README_videos.txt"))
    bad = [r for r in results if r["qa_ok"] is False]
    unchecked = [r for r in results if r["qa_ok"] is None]
    msg = f"{len(published)} vidéo(s) publiée(s) dans {dest}"
    if bad:
        msg += f" ; {len(bad)} avec des problèmes QA"
    if unchecked:
        msg += f" ; {len(unchecked)} sans QA"
    phase = final_phase(p, bad, coh)
    if phase == "à valider":
        msg += REVIEW
    msg += coherence_note(coh)
    p.status(phase=phase, message=msg, progress=1, outputs=published, results=results, coherence=coherence_mod.summary(coh))
    print(json.dumps({"published": len(published), "qa_problems": len(bad), "unchecked": len(unchecked), "dest": dest,
                      "coherence_ok": coh["ok"]}, ensure_ascii=False))
    return 2 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--lang", nargs="*")
    ap.add_argument("--sids", nargs="*")
    ap.add_argument("--skip-tts", action="store_true")
    ap.add_argument("--voiceover", choices=["with", "without", "both"], help="default: project.json voiceover (with)")
    ap.add_argument("--no-qa", action="store_true")
    ap.add_argument("--no-ocr", action="store_true")
    ap.add_argument("--stills", nargs="*")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--publish-only", action="store_true", help="no render: README + copy of every out/<lang>/*.mp4 to output_dir")
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--resume", action="store_true",
                    help="skip the videos already in build/renders that are newer than their timeline (after an interrupted run)")
    a = ap.parse_args()
    below_normal()
    p = Project(a.project)
    lex = Lexicon()
    if a.publish_only:
        sys.exit(publish_only(p, lex))
    langs = a.lang or p.languages
    sids = set(a.sids) if a.sids else None
    variants = p.voiced_variants(a.voiceover)
    if not a.skip_tts and True in variants:
        p.status(phase="narration", message="Synthèse vocale")
        tts_mod.run(p, langs, sids, quiet=True)
    p.status(phase="montage", message="Construction des timelines")
    built = build_mod.run(p, langs, sids, voiceover=a.voiceover)
    sync_engine()
    jobs = []
    if a.stills:
        for spec in a.stills:
            key, scene, frames = spec.split(":")
            for tl_path, v in built:
                if v["key"] == key:
                    sc = v["scenes"][int(scene)] if int(scene) < len(v["scenes"]) else {}
                    if sc.get("blind"):
                        print(f"still {spec} refused: scene {scene} of {key} is a blind take of the app (the agent does not look at it)")
                        continue
                    jobs.append({"kind": "still", "timeline": tl_path, "scene": int(scene), "frames": [int(f) for f in frames.split(",")],
                                 "outDir": p.path("build", "stills")})
        if not jobs:
            return
        jobs_path = p.path("build", "jobs_stills.json")
        save_json(jobs_path, {"publicDir": p.public, "jobs": jobs})
        run_node(jobs_path)
        return
    for tl_path, v in built:
        jobs.append({"kind": "video", "timeline": tl_path, "out": p.path("build", "renders", v["lang"], v["file"])})
    done = {"n": 0}

    def on_line(line):
        if line.startswith("RENDERED"):
            done["n"] += 1
            p.status(phase="rendu", message=f"{done['n']}/{len(jobs)} vidéos rendues", progress=round(done["n"] / len(jobs), 2))

    p.status(phase="rendu", message=f"0/{len(jobs)} vidéos rendues", progress=0)
    t0 = time.time()
    todo = jobs
    if a.resume:
        todo = [j for j in jobs if not (os.path.exists(j["out"]) and os.path.getmtime(j["out"]) > os.path.getmtime(j["timeline"]))]
        done["n"] = len(jobs) - len(todo)
        print(f"resume: {done['n']} video(s) already rendered, {len(todo)} to render", flush=True)
    if todo:
        run_jobs(p, "jobs.json", {"publicDir": p.public, "concurrency": a.concurrency}, todo, on_line)
    print(f"render: {len(todo)} video(s) in {time.time() - t0:.0f} s")
    results = []
    for (tl_path, v), job in zip(built, jobs):
        dst = p.path("out", v["lang"], v["file"])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(job["out"], dst)
        qa = None
        if not a.no_qa:
            import qa as qa_mod
            p.status(phase="contrôle", message=f"QA {v['lang']}/{v['file']}")
            qa = qa_mod.run(tl_path, dst, p.path("build", "qa", v["lang"]), p.forbidden(), ocr=not a.no_ocr)
        results.append({"lang": v["lang"], "file": dst, "duration_s": round(v["total"] / FPS, 1), "qa_ok": None if qa is None else qa["ok"],
                        "problems": [] if qa is None else qa["problems"]})
    coh = coherence_report(p)
    readme = write_readme(p, lex, coh)
    published = []
    if a.publish:
        dest = p.cfg.get("output_dir")
        if not dest:
            raise SystemExit("project.json has no output_dir")
        for r in results:
            target = os.path.join(dest, r["lang"].upper(), os.path.basename(r["file"]))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(r["file"], target)
            published.append(target)
        shutil.copy2(readme, os.path.join(dest, "README_videos.txt"))
    bad = [r for r in results if r["qa_ok"] is False]
    phase = final_phase(p, bad, coh)
    msg = f"{len(results)} vidéo(s) prête(s)" if not bad else f"{len(bad)} vidéo(s) avec des problèmes QA"
    p.status(phase=phase, message=msg + (REVIEW if phase == "à valider" else "") + coherence_note(coh), progress=1,
             outputs=published or [r["file"] for r in results], results=results, coherence=coherence_mod.summary(coh))
    print(json.dumps({"videos": len(results), "qa_problems": len(bad), "published": len(published), "coherence_ok": coh["ok"]},
                     ensure_ascii=False))
    if not coh["ok"]:
        print("cohérence : " + "; ".join((coh.get("errors") or [])[:3]) + " ... -> python coherence.py lint <projet>")
    if bad:
        sys.exit(2)


if __name__ == "__main__":
    main()
